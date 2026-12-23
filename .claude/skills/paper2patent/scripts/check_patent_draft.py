#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mechanical checks for a Chinese invention patent draft (patent content JSON).

Catches the formal defects that examiners and agents reject most often and
that a language model tends to miss when reviewing its own text:

- claim numbering, single final period, uncertain words, references to the
  description or figures inside claims;
- dependent-claim references (only earlier claims, 择一 for multiple
  dependency, no multiple-dependent claim based on another one), matching
  subject names, and a heuristic antecedent-basis check for "所述X";
- invention name length and consistency, abstract length (300 characters
  including punctuation), commercial or self-praising language;
- description completeness, figure numbering consistency between 附图说明,
  drawings and the abstract figure, step numbers used in drawings but never
  explained in the description;
- leftover 【待补充】 placeholders, missing claim-to-source support entries;
- feature-level support_map entries (S05-S11) and term_glossary consistency
  (S09/S10), plus the structured disclosure record and its six-month time
  window computed only from filing_date (G10-G21);
- claim-layout checks: reference bounds (C26), independent carrier-claim
  references to a method claim (C27), module_map (C28) and multi-independent
  layouts (C29), plus claim-1 step coverage/reachability and label coverage
  in the main figure (F11-F13);
- scope heuristics: code identifiers or negative limitations in claims,
  long enumerations or excessive length in claim 1, a revision/iteration
  mechanism in the claims that no drawing shows as a loop or decision,
  dependent claims that bundle several mechanisms, absolute wording beyond
  the evidence, drafting-process remarks inside the description, and a
  missing sufficiency audit (notes.sufficiency).

Usage:
    python check_patent_draft.py patent_content.json [--source paper.txt]
        [--json report.json]

Exit code 1 when any ERROR is found, otherwise 0. Warnings need a human or
model judgement; they are not automatically wrong.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patent_common import (  # noqa: E402
    DESCRIPTION_SECTIONS,
    DISCLOSURE_EVENT_TYPES,
    DISCLOSURE_STATUSES,
    FIGURE_NO_RE,
    GRACE_PERIOD_CASES,
    PROVENANCE_CATEGORIES,
    SOURCE_TYPES,
    STEP_ID_RE,
    abstract_figure_no,
    as_claim_int,
    as_paragraphs,
    claims_list,
    content_source_type,
    description_text,
    disclosure_object,
    is_invention_brief,
    normalize_drawings,
    normalize_support_map,
    normalize_term_glossary,
    normalize_text,
    parse_iso_date,
    read_json,
    six_months_before,
    support_map_is_legacy,
    visible_len,
)

# Uncertain / non-limiting wording that makes a claim unclear (专利审查指南
# 第二部分第二章 3.2.2 plus common agency style rules). Each entry is a regex.
CLAIM_FORBIDDEN = [
    (r"(?<![相均对平不])等(?![于同价效式距比差长分级待候])", "等"),
    (r"大约|约为|约(?=\d)|左右(?=[，。；、]|$)|(?<=\d)左右", "约/大约/左右"),
    (r"可以|可能|也许|或许", "可以/可能"),
    (r"例如|比如|诸如|譬如", "例如/比如"),
    (r"优选|最好是|最好地|尤其是|特别是", "优选/最好是/尤其是"),
    (r"必要时|如有必要|视情况", "必要时"),
    (r"(?<!最)接近|近似于|或类似物|类似的", "接近/或类似物"),  # 最接近 (closest) is definite
    (r"不限于|包括但不限于", "不限于"),
    (r"若干|某些|一些|某种程度上|基本上", "若干/某些/基本上"),
    (r"如说明书|如图\s*\d|如附图|参见图", "引用说明书/附图"),
    (r"本文|本论文|论文|作者|我们", "论文化用语"),
]
SPEC_FORBIDDEN = [
    (r"如权利要求\s*\d+\s*(?:至\s*\d+\s*)?(?:中任一项)?所述", "说明书中使用'如权利要求……所述'引用语"),
    (r"本文|本论文|该论文|这篇论文|我们提出|我们的|本工作|作者", "论文化用语（应改为'本发明/本实施例'）"),
]
# Drafting-process remarks that belong in the drafting notes, not the description.
META_COMMENTARY = (r"论文中|论文未|论文给出|论文所述|根据论文|依据论文|原论文|原文中|本草稿|本稿|初稿编制|编稿|撰写时|"
                   r"生成过程|未补入|不补造|未补造|未自行|独立运行|skill|交底书|invention_brief|来源类别|provenance")
# Technical clarifications ("该约束针对任务指令长度，而非音乐长度"; "修正回路并不表示重做全部模态处理")
# are wanted in the description and are deliberately not matched here.
ABSOLUTE_RE = re.compile(r"保证|必然|彻底|杜绝|完全避免|一切|绝对|百分之百|从根本上|始终能够|万无一失")
COMMERCIAL = r"最先进|最佳|最好的|世界领先|国际领先|国内领先|领先水平|革命性|颠覆性|首创|独一无二|完美|极大地|划时代|顶级|SOTA|state-of-the-art"

NAME_MAX = 25
ABSTRACT_MAX = 300
CLAIM_FEE_THRESHOLD = 10

CLAIM_NO_RE = re.compile(r"^\s*(\d+)\s*[\.．、]\s*")
REF_RE = re.compile(r"(?:根据|如)权利要求\s*(\d+)(?:\s*(?:或|、|至|到|-|～|~)\s*(\d+))*")
REF_ALL_NUMS_RE = re.compile(r"权利要求\s*([\d\s或、至到\-～~，,]+?)(?:中任一项|中任意一项|任一项)?所述")
SUBJECT_RE = re.compile(r"所述的?([^，,：:；;]{1,40}?)[，,]\s*其特征")


class Report:
    def __init__(self) -> None:
        self.items: list[dict[str, str]] = []

    def add(self, level: str, code: str, where: str, message: str) -> None:
        self.items.append({"level": level, "code": code, "where": where, "message": message})

    def error(self, code: str, where: str, message: str) -> None:
        self.add("ERROR", code, where, message)

    def warn(self, code: str, where: str, message: str) -> None:
        self.add("WARN", code, where, message)

    def info(self, code: str, where: str, message: str) -> None:
        self.add("INFO", code, where, message)

    @property
    def errors(self) -> int:
        return sum(1 for i in self.items if i["level"] == "ERROR")

    @property
    def warnings(self) -> int:
        return sum(1 for i in self.items if i["level"] == "WARN")


# ---------------------------------------------------------------------------
# Claims
# ---------------------------------------------------------------------------

def _expand_reference_expression(expr: str) -> list[int]:
    nums: list[int] = []
    for part in re.split(r"[或、，,]", expr):
        part = part.strip()
        if not part:
            continue
        rng = re.split(r"\s*(?:至|到|-|～|~)\s*", part)
        if len(rng) == 2 and rng[0].isdigit() and rng[1].isdigit():
            a, b = int(rng[0]), int(rng[1])
            a, b = min(a, b), max(a, b)
            # Guard against pathological ranges such as "1至999999999".
            nums.extend([a, b] if b - a > 10000 else range(a, b + 1))
        elif part.isdigit():
            nums.append(int(part))
    return nums


def parse_references(text: str, limit: int | None = 120) -> list[int]:
    """Return claim numbers referenced by a claim (expands ranges).

    ``limit`` restricts the search to the claim's opening words, which is
    enough for dependent claims. Pass ``None`` for carrier claims whose
    reference may sit near the end (C26/C27 need the whole claim).
    """
    head = text[:limit] if limit else text
    matches: list[tuple[int, str]] = []
    for match in REF_ALL_NUMS_RE.finditer(head):
        matches.append((match.start(), match.group(1)))
    for match in REF_RE.finditer(head):
        expr = re.sub(r"^(?:根据|如)权利要求\s*", "", match.group(0))
        matches.append((match.start(), expr))
    nums: list[int] = []
    for _, expr in sorted(matches, key=lambda item: item[0]):
        nums.extend(_expand_reference_expression(expr))
    # Preserve order while removing duplicates.
    seen: set[int] = set()
    unique: list[int] = []
    for num in nums:
        if num not in seen:
            seen.add(num)
            unique.append(num)
    return unique


def claim_subject(text: str, is_dependent: bool) -> str:
    body = CLAIM_NO_RE.sub("", text, count=1)
    if is_dependent:
        match = SUBJECT_RE.search(body[:160])
        return match.group(1).strip() if match else ""
    match = re.match(r"\s*(?:一种|一个)?(.+?)[，,]\s*其特征", body)
    return match.group(1).strip() if match else ""


def category(subject: str) -> str:
    for word in ("存储介质", "程序产品", "电子设备", "设备", "装置", "系统", "终端", "芯片", "方法"):
        if subject.endswith(word) or word in subject[-8:]:
            return word
    return subject[-4:]


def antecedent_terms(text: str) -> list[str]:
    terms = []
    for match in re.finditer(r"所述(?:的)?([一-鿿A-Za-z0-9]{2,16})", text):
        term = match.group(1)
        term = re.split(r"(?:包括|包含|进行|通过|根据|基于|采用|利用|对|将|为|是|与|和|及|中|的|在|由|从|经|被|按照|得到|生成|确定|输入|输出|可以|可|还|具体|分别|作为|用于|以|并|再|即|满足|大于|小于|等于|不小于|不大于)", term, maxsplit=1)[0]
        if len(term) >= 2:
            terms.append(term)
    return terms


def check_claims(data: dict[str, Any], report: Report) -> list[str]:
    claims = claims_list(data)
    if not claims:
        report.error("C00", "权利要求书", "没有权利要求。")
        return []
    if len(claims) > CLAIM_FEE_THRESHOLD:
        report.info("C01", "权利要求书", f"共{len(claims)}项权利要求；超过10项的部分每项需缴权利要求附加费。")

    texts: dict[int, str] = {}
    independent: list[int] = []
    multi: set[int] = set()
    parents: dict[int, list[int]] = {}
    for i, raw in enumerate(claims, start=1):
        where = f"权利要求{i}"
        m = CLAIM_NO_RE.match(raw)
        if not m:
            report.error("C02", where, "缺少阿拉伯数字编号（应为“1.”格式开头）。")
        elif int(m.group(1)) != i:
            report.error("C02", where, f"编号为{m.group(1)}，应顺序编号为{i}。")
        body = CLAIM_NO_RE.sub("", raw, count=1).strip()
        texts[i] = body
        periods = body.count("。")
        if not body.endswith("。"):
            report.error("C03", where, "权利要求应以句号结尾。")
        if periods > 1 or (periods == 1 and not body.endswith("。")):
            report.error("C03", where, "权利要求中间出现句号；每项权利要求只允许结尾一个句号。")
        if "其特征" not in body:
            report.warn("C04", where, "未使用“其特征在于”划分前序部分与特征部分。")
        for pattern, label in CLAIM_FORBIDDEN:
            for hit in re.finditer(pattern, body):
                snippet = body[max(0, hit.start() - 8): hit.end() + 8]
                level = "ERROR" if label not in {"若干/某些/基本上"} else "WARN"
                report.add(level, "C05", where, f"不确定/不当用语“{hit.group(0)}”（{label}）：…{snippet}…")
        if re.search(r"[（(]\s*(?:见|参见)?图", body):
            report.warn("C06", where, "括号内引用附图；权利要求中只可在技术特征后括注附图标记数字。")
        if re.search(COMMERCIAL, body, flags=re.IGNORECASE):
            report.error("C07", where, "权利要求中出现宣传性用语。")

        refs = parse_references(body) if re.match(r"\s*(?:根据|如|按照)权利要求", body) else []
        if refs:
            parents[i] = refs
            if any(r >= i for r in refs):
                report.error("C10", where, f"引用了在后或自身的权利要求{refs}；从属权利要求只能引用在前的权利要求。")
            if len(set(refs)) > 1:
                multi.add(i)
                if not re.search(r"或|任一项|任意一项", body[:120]):
                    report.error("C11", where, "多项从属权利要求应以择一方式引用（“或”/“中任一项”）。")
        else:
            independent.append(i)
            embedded = parse_references(body)
            if embedded and any(r >= i for r in embedded):
                report.error("C10", where, "引用了在后或自身的权利要求。")

    for i, refs in parents.items():
        if i in multi:
            for r in refs:
                if r in multi:
                    report.error("C12", f"权利要求{i}", f"多项从属权利要求不得作为另一项多项从属权利要求的引用基础（引用了权利要求{r}）。")

    # Subject names and categories.
    subjects = {i: claim_subject(texts[i], i in parents) for i in texts}
    for i, refs in parents.items():
        own = subjects.get(i, "")
        for r in refs:
            if r not in subjects or r >= i:
                continue
            parent_subject = subjects[r]
            if own and parent_subject and category(own) != category(parent_subject):
                report.error("C13", f"权利要求{i}", f"主题“{own}”与被引用的权利要求{r}的主题“{parent_subject}”类型不一致。")
            elif own and parent_subject and own not in parent_subject and parent_subject not in own:
                report.warn("C13", f"权利要求{i}", f"主题名称“{own}”与权利要求{r}的“{parent_subject}”不一致。")

    # Antecedent basis (heuristic).
    def ancestry_text(i: int, seen: set[int] | None = None) -> str:
        seen = seen or set()
        if i in seen:
            return ""
        seen.add(i)
        text = texts.get(i, "")
        for r in parents.get(i, []):
            if r < i:
                text += "\n" + ancestry_text(r, seen)
        return text

    particles = set("的包进通根基采利对将为是与和及中在由从经被按得生确输可还具分作用以并再即满大小等不时后前内上下之所")
    for i, body in texts.items():
        for match in re.finditer(r"所述(?:的)?", body):
            before = body[: match.start()]
            if re.search(r"(?:权利要求\s*\d+|任一项|任意一项|之一)\s*$", before):
                continue  # "权利要求1所述的…" is a reference, not an antecedent use
            captured_match = re.match(r"([\u4e00-\u9fffA-Za-z0-9]{2,16})", body[match.end():])
            if not captured_match:
                continue
            captured = captured_match.group(1)
            context = (before + "\n" + "\n".join(ancestry_text(r) for r in parents.get(i, [])))
            context = context.replace("其特征在于", "").replace("其特征是", "")
            longest = 0
            for size in range(len(captured), 1, -1):
                if captured[:size] in context:
                    longest = size
                    break
            threshold = 2 if (len(captured) == 2 or captured[2] in particles) else 3
            if longest < threshold:
                shown = (antecedent_terms("所述" + captured) or [captured])[0]
                report.warn("C14", f"权利要求{i}", f"“所述{shown}”在本权利要求前文及其引用的权利要求中找不到引用基础。")

    if not independent:
        report.error("C15", "权利要求书", "没有独立权利要求。")
    elif independent[0] != 1:
        report.error("C15", "权利要求书", "权利要求1应为独立权利要求。")
    data["_independent_claims"] = independent
    return claims


# ---------------------------------------------------------------------------
# Name / abstract / description
# ---------------------------------------------------------------------------

def check_name_and_abstract(data: dict[str, Any], claims: list[str], report: Report) -> None:
    name = str(data.get("invention_name") or "").strip()
    if not name:
        report.error("N01", "发明名称", "缺少发明名称。")
    else:
        core = re.sub(r"^一种", "", name)
        if visible_len(core) > NAME_MAX:
            report.warn("N02", "发明名称", f"发明名称{visible_len(core)}字，一般不超过{NAME_MAX}字。")
        if re.search(r"[A-Za-z]{2,}", core):
            report.warn("N03", "发明名称", "发明名称含英文/型号/商品名，一般应使用中文技术术语。")
        if re.search(COMMERCIAL, core, flags=re.IGNORECASE):
            report.error("N04", "发明名称", "发明名称含宣传用语。")
        if claims:
            first = CLAIM_NO_RE.sub("", claims[0], count=1)
            first_subject = claim_subject(first, False)
            key = re.split(r"[、及和与]", core)[0]
            key = re.sub(r"(方法|装置|系统|设备)$", "", key)
            if key and key[:4] not in first:
                report.warn("N05", "权利要求1", f"权利要求1主题“{first_subject}”未体现发明名称“{name}”。")

    abstract = " ".join(as_paragraphs(data.get("abstract")))
    if not abstract:
        report.error("A01", "说明书摘要", "缺少说明书摘要。")
        return
    length = visible_len(abstract)
    if length > ABSTRACT_MAX:
        report.error("A02", "说明书摘要", f"摘要{length}字（含标点），超过{ABSTRACT_MAX}字。")
    if name:
        core = re.sub(r"^一种", "", name)
        head = re.split(r"[、及]", core)[0]
        if head[:6] not in abstract:
            report.warn("A03", "说明书摘要", "摘要未写明发明名称。")
    if re.search(COMMERCIAL, abstract, flags=re.IGNORECASE):
        report.error("A04", "说明书摘要", "摘要含商业性宣传用语。")
    if len(as_paragraphs(data.get("abstract"))) > 1:
        report.warn("A05", "说明书摘要", "摘要一般写成一段。")


def check_description(data: dict[str, Any], report: Report) -> None:
    desc = data.get("description")
    if not isinstance(desc, dict):
        report.error("D01", "说明书", "description 应为包含五个部分的对象。")
        return
    for key, heading in DESCRIPTION_SECTIONS:
        if not as_paragraphs(desc.get(key)):
            report.error("D02", f"说明书/{heading}", "该部分为空。")
    full = "\n".join(as_paragraphs(desc))
    for pattern, label in SPEC_FORBIDDEN:
        for hit in re.finditer(pattern, full):
            snippet = full[max(0, hit.start() - 10): hit.end() + 10].replace("\n", " ")
            report.warn("D03", "说明书", f"{label}：…{snippet}…")
            break
    if re.search(COMMERCIAL, full, flags=re.IGNORECASE):
        hit = re.search(COMMERCIAL, full, flags=re.IGNORECASE)
        report.warn("D04", "说明书", f"出现宣传性用语“{hit.group(0)}”。")
    meta = sorted({m.group(0) for m in re.finditer(META_COMMENTARY, full, flags=re.IGNORECASE)})
    if meta:
        hit = re.search(META_COMMENTARY, full, flags=re.IGNORECASE)
        snippet = full[max(0, hit.start() - 15): hit.end() + 15].replace("\n", " ")
        report.warn("D08", "说明书", f"疑似撰写过程说明或对论文的引用（{'、'.join(meta)}）：…{snippet}…；"
                    "技术正文只保留理解方案所需的内容和真实的证据边界，其余移入撰写说明（notes）。")
    embodiments = "\n".join(as_paragraphs(desc.get("embodiments")))
    if embodiments and len(re.sub(r"\s", "", embodiments)) < 1500:
        report.warn("D05", "说明书/具体实施方式", "具体实施方式偏短（<1500字），可能不足以支持权利要求或充分公开。")
    background = "\n".join(as_paragraphs(desc.get("background")))
    if background and not re.search(r"问题|缺陷|不足|难以|无法|局限", background):
        report.warn("D06", "说明书/背景技术", "背景技术未写明现有技术存在的问题。")
    content = "\n".join(as_paragraphs(desc.get("invention_content")))
    if content and not re.search(r"有益效果|技术效果|能够|从而", content):
        report.warn("D07", "说明书/发明内容", "发明内容未说明有益效果。")


def _bigrams(text: str) -> set[str]:
    return {text[index:index + 2] for index in range(len(text) - 1)} if len(text) > 1 else set()


def check_figures(data: dict[str, Any], report: Report) -> None:
    desc = data.get("description") if isinstance(data.get("description"), dict) else {}
    drawing_desc = "\n".join(as_paragraphs(desc.get("drawing_description")))
    described = sorted({int(n) for n in FIGURE_NO_RE.findall(drawing_desc)})
    figures, legacy_warnings = normalize_drawings(data)
    drawn = sorted(f["figure_no"] for f in figures)
    for w in legacy_warnings:
        report.warn("F00", "说明书附图", w)
    if drawn and drawn != list(range(1, len(drawn) + 1)):
        report.error("F01", "说明书附图", f"附图编号应为图1、图2……连续编号，当前为{drawn}。")
    if described and drawn and described != drawn:
        report.error("F02", "附图说明", f"附图说明中的图号{described}与说明书附图{drawn}不一致。")
    if drawn and not described:
        report.error("F02", "附图说明", "有说明书附图但附图说明未逐图说明。")
    fig_no = abstract_figure_no(data)
    if drawn:
        if fig_no is None:
            report.warn("F03", "摘要附图", "未指定摘要附图（abstract_figure）。")
        elif fig_no not in drawn:
            report.error("F03", "摘要附图", f"指定的摘要附图图{fig_no}不存在。")
    embodiments = "\n".join(as_paragraphs(desc.get("embodiments")))
    for n in drawn:
        if embodiments and f"图{n}" not in re.sub(r"\s", "", embodiments):
            report.warn("F04", f"图{n}", "具体实施方式中没有结合该附图进行说明。")
    full_desc = "\n".join(as_paragraphs(desc))
    for fig in figures:
        n = fig["figure_no"]
        node_ids = {node["id"] for node in fig.get("nodes", [])}
        for edge in fig.get("edges", []):
            if edge["from"] not in node_ids or edge["to"] not in node_ids:
                report.error("F05", f"图{n}", f"连线{edge['from']}→{edge['to']}引用了不存在的节点。")
        for node in fig.get("nodes", []):
            label = node.get("label", "")
            if FIGURE_NO_RE.search(label):
                report.error("F06", f"图{n}", f"节点“{label}”中含图号；图号只能写在附图下方。")
            for step in re.findall(r"S\d{2,4}", label):
                if step not in full_desc:
                    report.warn("F07", f"图{n}", f"步骤编号{step}未在说明书中出现。")
            if node.get("ref") and str(node["ref"]) not in full_desc:
                report.error("F08", f"图{n}", f"附图标记{node['ref']}未在说明书文字部分出现（实施细则第二十一条）。")
        if fig.get("container", {}) and isinstance(fig.get("container"), dict) and fig["container"].get("ref"):
            ref = str(fig["container"]["ref"])
            if ref not in full_desc:
                report.error("F08", f"图{n}", f"附图标记{ref}未在说明书文字部分出现。")
        if len(fig.get("nodes", [])) > 1 and not fig.get("edges"):
            report.warn("F09", f"图{n}", "附图没有任何连接关系；请按论文原图或说明书补充明确的连线。")

    # Claim-1 step coverage / reachability in the main figure (图1 or 摘要附图).
    claims = claims_list(data)
    claim1 = claims[0] if claims else ""
    steps: list[str] = []
    for match in STEP_ID_RE.finditer(claim1):
        if match.group(0) not in steps:
            steps.append(match.group(0))
    main_figures = [fig for fig in figures if fig["figure_no"] == 1 or (fig_no is not None and fig["figure_no"] == fig_no)]
    if steps and main_figures:
        step_nodes: dict[str, set[str]] = {step: set() for step in steps}
        for fig in main_figures:
            for node in fig.get("nodes", []):
                node_id = str(node.get("id", ""))
                node_value = f"{node_id} {node.get('label', '')}"
                for step in steps:
                    if step in node_value:
                        step_nodes[step].add(node_id)
        missing = [step for step in steps if not step_nodes[step]]
        if missing:
            report.warn("F11", "说明书附图", f"权利要求1含步骤编号{'、'.join(missing)}，"
                        "但主图（图1或摘要附图）的节点未覆盖这些步骤。")
        adjacency: dict[str, set[str]] = {}
        for fig in main_figures:
            for edge in fig.get("edges", []):
                adjacency.setdefault(edge["from"], set()).add(edge["to"])

        def reachable(start: str, target: str) -> bool:
            seen: set[str] = set()
            stack = [start]
            while stack:
                current = stack.pop()
                if current == target:
                    return True
                if current in seen:
                    continue
                seen.add(current)
                stack.extend(adjacency.get(current, ()))
            return False

        for previous, current in zip(steps, steps[1:]):
            if previous == current:
                continue
            previous_nodes = step_nodes.get(previous, set())
            current_nodes = step_nodes.get(current, set())
            if not previous_nodes or not current_nodes:
                continue
            if any(reachable(start, target) for start in previous_nodes for target in current_nodes):
                continue
            if any(reachable(target, start) for start in previous_nodes for target in current_nodes):
                report.warn("F12", "说明书附图", f"权利要求1的相邻步骤{previous}→{current}在主图中仅反向可达，"
                            "请核对流程方向和依赖关系。")
            else:
                report.warn("F12", "说明书附图", f"权利要求1的相邻步骤{previous}→{current}在主图中无可达路径，"
                            "请补全流程图中的中间步骤或连接。")

    # Node labels should be traceable to the claims and description wording.
    corpus_norm = normalize_text("\n".join(claims) + "\n" + description_text(data))
    corpus_grams = _bigrams(corpus_norm)
    for fig in figures:
        grams: set[str] = set()
        for node in fig.get("nodes", []):
            label = normalize_text(STEP_ID_RE.sub("", str(node.get("label", ""))))
            grams |= _bigrams(label)
        if not grams:
            continue
        coverage = len(grams & corpus_grams) / len(grams)
        if coverage < 0.5:
            report.warn("F13", f"图{fig['figure_no']}",
                        f"节点标签与权利要求/说明书的 2-gram 覆盖率仅{coverage:.0%}（<50%）；"
                        "请核对标签是否来自论文与说明书中的同一术语。")


def check_support_and_gaps(data: dict[str, Any], claims: list[str], report: Report) -> None:
    support = data.get("support_map")
    if not isinstance(support, dict) or not support:
        report.warn("S01", "support_map", "未提供权利要求-论文出处对照（support_map）；无法追溯忠实性。")
    else:
        for i in range(1, len(claims) + 1):
            refs = support.get(str(i)) or support.get(i)
            if not refs:
                report.warn("S02", f"权利要求{i}", "support_map 中缺少该权利要求的论文出处。")
    all_text = json.dumps({k: data.get(k) for k in ("abstract", "claims", "description")}, ensure_ascii=False)
    placeholders = re.findall(r"【待补充[^】]*】", all_text)
    gaps = as_paragraphs(data.get("gaps"))
    if placeholders:
        report.info("G01", "全文", f"仍有{len(placeholders)}处【待补充】占位，需由申请人补充材料。")
        if not gaps:
            report.error("G02", "gaps", "正文有【待补充】占位，但 gaps 列表为空。")
    abstract_claims = "\n".join(claims)
    if "【待补充" in abstract_claims:
        report.warn("G03", "权利要求书", "权利要求中含【待补充】占位，提交前必须替换。")


# Code identifiers (gt_lyric, auto_prompt_audio_type, promptType, `idx`), but not
# math variables with subscripts (x_pkg, s_j, p_teacher), which claims may use.
CODE_IDENT_RE = re.compile(
    r"`[^`]+`"
    r"|(?<![A-Za-z0-9_])[a-z]{2,}[a-z0-9]*(?:_[a-z0-9]+)+(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])[a-z]+(?:_[a-z0-9]+){2,}(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])[a-z]+[A-Z][A-Za-z0-9]+(?![A-Za-z0-9_])"
)
NEGATIVE_RE = re.compile(r"不包括|不包含|不含有?|不设置|不设有|不具有|无需|省略|不采用|不使用|不存在")
LOOP_TEXT_RE = re.compile(r"修订|重试|重新生成|重新执行|迭代|循环|返回至|返回到|直至|直到|未通过|轮数|收敛|重复执行")


def _has_content(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return bool(value)
    return True


def check_support_details(data: dict[str, Any], claims: list[str], report: Report) -> None:
    """Feature-level support checks (S05-S08, S11). Legacy maps stay valid."""
    support = data.get("support_map")
    if not isinstance(support, dict) or not support:
        return
    if support_map_is_legacy(support):
        report.info("S05", "support_map", "support_map 使用旧字符串格式；建议改为逐特征对象"
                    "（claim/feature/location/quote/description），以便核对说明书依据。")
    normalized = normalize_support_map(support)
    desc_norm = normalize_text(description_text(data))
    source = data.get("_source_text")
    source_norm = normalize_text(source) if isinstance(source, str) and source.strip() else ""
    for key, entries in normalized.items():
        key_num = as_claim_int(key)
        if key_num is None or key_num < 1 or key_num > len(claims):
            report.warn("S08", f"support_map[{key}]", "support_map 的键不是有效权利要求编号"
                        f"（应为1–{len(claims)}的数字）。")
        for entry in entries:
            if entry["legacy"]:
                continue
            where = f"support_map[{key}]"
            if entry["claim"] is None:
                report.warn("S08", where, "v2 条目的 claim 缺失或不是数字。")
            elif key_num is not None and entry["claim"] != key_num:
                report.warn("S08", where, f"v2 条目的 claim={entry['claim']} 与键 {key} 不一致。")
            missing = [name for name in ("location", "quote") if not entry[name]]
            if missing:
                report.warn("S07", where, f"v2 条目缺少 {'、'.join(missing)}；"
                            "特征级对照需要论文出处和原文摘录。")
            feature = normalize_text(entry["feature"])
            if not feature:
                report.warn("S06", where, "v2 条目缺少 feature。")
            elif feature not in desc_norm:
                report.warn("S06", where, f"特征“{entry['feature'][:30]}”在说明书文字中找不到对应表述。")
            if source_norm and entry["quote"]:
                if normalize_text(entry["quote"]) not in source_norm:
                    report.warn("S11", where, f"原文摘录“{entry['quote'][:30]}”在 --source 论文文本中找不到。")
    return


BRIEF_REFERENCE_FIELDS = ("slug", "version", "status", "frozen_at", "sha256", "contributions_confirmed")


def _normalized_handover_text(data: dict[str, Any]) -> str:
    """Text of gaps + notes.handover, used by S13/B04 containment checks."""
    parts: list[str] = []
    parts.extend(as_paragraphs(data.get("gaps")))
    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    raw = notes.get("handover")
    if isinstance(raw, dict):
        for category, items in raw.items():
            parts.append(str(category))
            parts.extend(as_paragraphs(items))
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                parts.extend(str(item.get(key) or "") for key in
                             ("category", "item", "why", "source_item"))
            else:
                parts.extend(as_paragraphs(item))
    return normalize_text("\n".join(parts))


def _handover_mentions(feature: str, handover_text: str, source_item: str = "") -> bool:
    if source_item and normalize_text(source_item) in handover_text:
        return True
    probe = normalize_text(feature)
    if not probe:
        return False
    if probe in handover_text:
        return True
    short = probe[:12]
    return len(short) >= 6 and short in handover_text


def _brief_open_items(brief: Any) -> list[dict[str, Any]]:
    if not isinstance(brief, dict):
        return []
    sections = brief.get("sections") if isinstance(brief.get("sections"), dict) else {}
    section = sections.get("11_open_items_and_next_steps") if isinstance(sections, dict) else None
    if not isinstance(section, dict) or not isinstance(section.get("open_items"), list):
        return []
    return [item for item in section["open_items"] if isinstance(item, dict)]


def check_brief_mode(data: dict[str, Any], report: Report) -> None:
    """Invention-brief input mode: reference/freeze gate (B01/B02), notes
    source categories (B03), open-item handoff (B04), and the brief-specific
    support-map checks S12 (location prefix), S13 (unverified handover) and
    S14 (provenance). Paper mode is unaffected.
    """
    raw_source_type = data.get("source_type")
    if raw_source_type not in (None, "") and str(raw_source_type).strip() not in SOURCE_TYPES:
        report.error("B01", "source_type", f"source_type 非法：{raw_source_type!r}；应为 paper 或 invention_brief。")
    if not is_invention_brief(data):
        if data.get("_brief_given"):
            report.error("B01", "invention_brief", "提供了 --brief，但 source_type 不是 invention_brief。")
        if isinstance(data.get("invention_brief"), dict):
            report.error("B01", "invention_brief",
                         "提供了 invention_brief 来源引用，但 source_type 不是 invention_brief。")
        return

    reference = data.get("invention_brief")
    if not isinstance(reference, dict):
        report.error("B01", "invention_brief", "invention_brief 模式需要 invention_brief 来源引用对象。")
        reference = {}
    else:
        missing = [field for field in BRIEF_REFERENCE_FIELDS if field not in reference]
        if missing:
            report.error("B01", "invention_brief", f"来源引用缺少字段：{'、'.join(missing)}。")
        if reference.get("status") != "frozen_for_drafting":
            report.error("B01", "invention_brief.status",
                         "paper2patent 只接受 status=frozen_for_drafting 的交底书。")
        if not str(reference.get("slug") or "").strip():
            report.error("B01", "invention_brief.slug", "来源引用缺少 slug。")
        if not isinstance(reference.get("version"), int) or isinstance(reference.get("version"), bool) or reference.get("version") < 1:
            report.error("B01", "invention_brief.version", "来源引用 version 应为 ≥1 的整数。")
        if parse_iso_date(reference.get("frozen_at")) is None:
            report.error("B01", "invention_brief.frozen_at", "来源引用 frozen_at 应为有效日期。")
        sha = str(reference.get("sha256") or "").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            report.error("B01", "invention_brief.sha256", "来源引用 sha256 应为 64 位小写十六进制。")
        if reference.get("contributions_confirmed") is not True:
            report.error("B02", "invention_brief.contributions_confirmed",
                         "交底书需要确认用户实质性贡献（contributions_confirmed=true）。")

    if data.get("_cli"):
        if not data.get("_brief_given"):
            report.error("B02", "invention_brief", "交底书模式缺少 --brief <invention_brief.json>。")
        if not data.get("_source_given"):
            report.error("B02", "source", "交底书模式缺少 --source <invention_brief.md>，以核对引文与冻结哈希。")

    if data.get("_brief_error"):
        report.error("B02", "invention_brief", str(data.get("_brief_error")))

    brief = data.get("_brief")
    if isinstance(brief, dict):
        if brief.get("source_type") != "invention_brief":
            report.error("B01", "brief.source_type", "交底书文件的 source_type 应为 invention_brief。")
        if brief.get("status") != "frozen_for_drafting":
            report.error("B01", "brief.status", "交底书文件不是 frozen_for_drafting，不能交给 paper2patent。")
        if reference:
            if str(brief.get("slug") or "").strip() != str(reference.get("slug") or "").strip():
                report.error("B01", "brief.slug", "交底书文件的 slug 与来源引用不一致。")
            if brief.get("version") != reference.get("version"):
                report.error("B02", "brief.version", "交底书文件的 version 与来源引用不一致。")
            if brief.get("frozen_at") != reference.get("frozen_at"):
                report.error("B01", "brief.frozen_at", "交底书文件的 frozen_at 与来源引用不一致。")
            if str(brief.get("sha256") or "").strip() != str(reference.get("sha256") or "").strip():
                report.error("B02", "brief.sha256", "交底书文件的 sha256 与来源引用不一致。")
        contribution = brief.get("sections", {}).get("10_contributions_and_confirmations", {}) \
            if isinstance(brief.get("sections"), dict) else {}
        user_contribution = contribution.get("user_substantive_contribution") if isinstance(contribution, dict) else None
        if not isinstance(user_contribution, dict) or user_contribution.get("present") is not True \
                or user_contribution.get("confirmed") is not True:
            report.error("B02", "brief.user_substantive_contribution",
                         "交底书缺少已确认的用户实质性贡献，不能进入专利撰写。")
        source_bytes = data.get("_source_bytes")
        if isinstance(source_bytes, (bytes, bytearray)) and str(brief.get("sha256") or "").strip():
            actual = hashlib.sha256(bytes(source_bytes)).hexdigest()
            if actual != str(brief.get("sha256")).strip():
                report.error("B02", "source.sha256",
                             f"--source 交底书 Markdown 的 SHA-256 与交底书文件不一致（实际 {actual}）。")

    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    categories = notes.get("source_categories")
    if not isinstance(categories, dict):
        report.error("B03", "notes.source_categories", "交底书模式需要在 notes.source_categories 列出五种来源类别。")
    else:
        missing_categories = [name for name in PROVENANCE_CATEGORIES if name not in categories]
        if missing_categories:
            report.error("B03", "notes.source_categories",
                         f"notes.source_categories 缺少类别：{'、'.join(missing_categories)}。")

    support = data.get("support_map")
    normalized = normalize_support_map(support)
    handover_text = _normalized_handover_text(data)
    for key, entries in normalized.items():
        for entry in entries:
            location = entry["location"]
            if not location.startswith("交底书§"):
                report.error("S12", f"support_map[{key}]",
                             f"交底书模式的 location 应以“交底书§”开头，当前为“{location[:30]}”。")
            if entry["legacy"]:
                report.error("S14", f"support_map[{key}]",
                             "交底书模式要求 v2 支持映射并填写 provenance；旧字符串格式无法溯源。")
                continue
            provenance = entry.get("provenance") or ""
            if not provenance:
                report.error("S14", f"support_map[{key}]", "v2 条目缺少 provenance 来源类别。")
            elif provenance not in PROVENANCE_CATEGORIES:
                report.error("S14", f"support_map[{key}]",
                             f"provenance 非法：{provenance!r}；应为 {'/'.join(PROVENANCE_CATEGORIES)}。")
            if provenance in {"proposed", "to_verify"} and not _handover_mentions(entry["feature"], handover_text):
                report.error("S13", f"support_map[{key}]",
                             f"来源类别为 {provenance} 的特征“{entry['feature'][:30]}”必须在 gaps 或 notes.handover 中交接。")

    if isinstance(brief, dict):
        for item in _brief_open_items(brief):
            if item.get("status") == "closed" or item.get("affects_drafting") is False:
                continue
            identifier = str(item.get("id") or "").strip()
            text = str(item.get("item") or "").strip()
            mentioned = bool(identifier and _handover_mentions("", handover_text, source_item=identifier))
            if not mentioned and text:
                mentioned = _handover_mentions(text, handover_text)
            if not mentioned:
                report.error("B04", "notes.handover",
                             f"交底书第 11 节的开放项“{identifier or text[:20]}”未在 gaps 或 notes.handover 中交接"
                             "（请填写 source_item）。")


def check_term_glossary(data: dict[str, Any], claims: list[str], report: Report) -> None:
    """Term consistency checks (S09-S10)."""
    raw = data.get("term_glossary")
    if raw is None:
        return
    entries = normalize_term_glossary(raw)
    if not entries:
        return
    desc_norm = normalize_text(description_text(data))
    for entry in entries:
        term = entry["term"]
        term_norm = normalize_text(term)
        where = f"term_glossary[{term or '?'}]"
        if not term_norm:
            report.warn("S09", where, "term_glossary 条目缺少 term。")
            continue
        if term_norm not in desc_norm:
            report.warn("S09", where, f"规范术语“{term}”未在说明书文字中出现。")
        for claim_no in entry["claims"]:
            if claim_no < 1 or claim_no > len(claims):
                report.warn("S10", f"权利要求{claim_no}", f"term_glossary 中的权利要求{claim_no}越界。")
                continue
            claim_norm = normalize_text(claims[claim_no - 1])
            if term_norm in claim_norm:
                continue
            aliases = [alias for alias in entry["aliases"]
                       if normalize_text(alias) and normalize_text(alias) in claim_norm]
            if aliases:
                report.warn("S10", f"权利要求{claim_no}", f"权利要求{claim_no}未使用规范术语“{term}”，"
                            f"而是出现别名“{'、'.join(aliases)}”；请在权利要求中统一术语。")
            else:
                report.warn("S10", f"权利要求{claim_no}", f"term_glossary 声明权利要求{claim_no}使用“{term}”，"
                            "但该权项中未出现该术语。")


def check_disclosure(data: dict[str, Any], report: Report) -> None:
    """Structured disclosure/time-window checks (G10-G21)."""
    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    legacy = str(notes.get("disclosure_status") or "").strip()
    disclosure, present = disclosure_object(data)
    if present:
        if not isinstance(disclosure, dict):
            report.error("G10", "disclosure", "disclosure 应为包含 status/filing_date/events/grace_period_case 的对象。")
        else:
            status = disclosure.get("status")
            if status not in DISCLOSURE_STATUSES:
                report.error("G10", "disclosure.status",
                             f"status 非法：{status!r}；应为 not_public/public/unknown。")
            filing_raw = disclosure.get("filing_date")
            filing_missing = filing_raw in (None, "")
            filing = None
            if not filing_missing:
                filing = parse_iso_date(filing_raw)
                if filing is None:
                    report.error("G10", "disclosure.filing_date",
                                 f"filing_date 非法：{filing_raw!r}；应为 YYYY-MM-DD 或 null。")
            events_raw = disclosure.get("events", [])
            if events_raw is None:
                events_raw = []
            if not isinstance(events_raw, list):
                report.error("G10", "disclosure.events", "events 应为数组。")
                events: list[Any] = []
            else:
                events = events_raw
            for index, event in enumerate(events, start=1):
                where = f"disclosure.events[{index}]"
                if not isinstance(event, dict):
                    report.error("G10", where, "事件条目应为对象。")
                    continue
                event_type = event.get("type")
                if event_type not in DISCLOSURE_EVENT_TYPES:
                    report.error("G10", where, f"事件类型{event_type!r}非法；"
                                 "可用类型见 document-generation.md。")
            grace = disclosure.get("grace_period_case")
            grace_filled = grace not in (None, "")
            if grace_filled and grace not in GRACE_PERIOD_CASES:
                report.error("G16", "disclosure.grace_period_case",
                             f"grace_period_case 非法：{grace!r}。")
            if grace_filled and status != "public":
                report.error("G16", "disclosure.grace_period_case",
                             "status 不是 public，却填写了宽限期情形。")
            if grace in GRACE_PERIOD_CASES:
                report.warn("G17", "disclosure.grace_period_case",
                            "已填写宽限期情形：须在申请时声明，并自申请日起两个月内提交证明；"
                            "普通国际会议不当然属于学术会议情形，需核实会议性质。")
            if status == "public":
                if not events:
                    report.error("G11", "disclosure.events", "status=public 但未列出任何公开事件。")
                if filing_missing:
                    report.warn("G15", "disclosure.filing_date", "status=public 但缺少申请日，"
                                "无法判断六个月宽限期是否覆盖公开事件。")
            elif status == "unknown":
                report.info("G18", "disclosure.status", "公开状态为 unknown；请核实后再决定是否申请。")
            elif status == "not_public" and events:
                report.warn("G21", "disclosure.events", "status=not_public 但列有公开事件，请核对状态或删除事件。")
            for index, event in enumerate(events, start=1):
                if not isinstance(event, dict):
                    continue
                date_raw = event.get("date")
                event_date = parse_iso_date(date_raw)
                if date_raw in (None, "") or event_date is None:
                    report.warn("G12", f"disclosure.events[{index}]", "事件日期缺失或格式非法（应为 YYYY-MM-DD）。")
                    continue
                if filing is None:
                    continue
                cutoff = six_months_before(filing)
                if event_date < cutoff:
                    report.warn("G13", f"disclosure.events[{index}]",
                                f"公开日期{event_date.isoformat()}早于申请日前六个月（{cutoff.isoformat()}）；"
                                "该公开通常构成现有技术。")
                elif event_date < filing:
                    report.warn("G14", f"disclosure.events[{index}]",
                                f"公开日期{event_date.isoformat()}在申请日前六个月内；仅专利法第24条四类情形可能挽救新颖性，"
                                "arXiv、代码发布、演讲和一般会议不适用。")
    elif legacy:
        report.info("G19", "notes.disclosure_status",
                    "未提供结构化 disclosure；目前仅依据 notes.disclosure_status 的文字记录。")
    if not present and not legacy:
        description = data.get("description")
        has_description = isinstance(description, dict) and any(as_paragraphs(value) for value in description.values())
        if has_description or bool(notes):
            report.warn("G20", "disclosure", "完整草稿既未提供结构化 disclosure，也没有 notes.disclosure_status；"
                        "请在申请前记录公开状态、日期和事件。")
    return


CARRIER_CATEGORIES = {"电子设备", "存储介质", "程序产品"}
MODULE_NAME_RE = re.compile(r"([\u4e00-\u9fffA-Za-z0-9]{2,20}模块)")
MODULE_PREFIX_RE = re.compile(
    r"^(?:各个|至少一个|包括|包含|所述|用于|以及|和|及|与|各|一个|多个|的)+"
)
MODULE_CONNECTOR_RE = re.compile(r"\s*(?:以及|和|及|与)\s*")
GENERIC_MODULES = {
    "模块", "各模块", "该模块", "所述模块", "多个模块", "一个模块",
    "至少一个模块", "程序模块", "功能模块",
}


def _strip_module_prefix(name: str) -> str:
    name = name.strip()
    while name:
        stripped = MODULE_PREFIX_RE.sub("", name, count=1).strip()
        if stripped == name:
            break
        name = stripped
    return name


def _split_module_parts(name: str) -> list[str]:
    positions: list[tuple[int, int]] = []
    for match in MODULE_CONNECTOR_RE.finditer(name):
        left = name[:match.start()].rstrip()
        right = name[match.end():].strip()
        # Split only when both sides are already module names. This keeps a
        # compound name such as "图像获取与处理模块" intact.
        if left.endswith("模块") and right.endswith("模块"):
            positions.append((match.start(), match.end()))
    if not positions:
        return [name]
    parts: list[str] = []
    start = 0
    for left_index, right_index in positions:
        part = _strip_module_prefix(name[start:left_index])
        if part:
            parts.append(part)
        start = right_index
    tail = _strip_module_prefix(name[start:])
    if tail:
        parts.append(tail)
    return parts


def _extract_module_names(text: str, mapped_norm: set[str]) -> list[str]:
    names: list[str] = []
    for raw in MODULE_NAME_RE.findall(text):
        name = _strip_module_prefix(raw)
        if not name:
            continue
        # A complete mapped name wins over splitting: compound names such as
        # "图像获取与处理模块" must not be broken into two modules.
        if normalize_text(raw) in mapped_norm or normalize_text(name) in mapped_norm:
            names.append(name)
            continue
        names.extend(_split_module_parts(name))
    return names


def check_claim_layout(data: dict[str, Any], claims: list[str], report: Report) -> None:
    """Claim-layout checks (C26-C29)."""
    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    texts: dict[int, str] = {}
    parents: dict[int, list[int]] = {}
    independent: list[int] = []
    for index, raw in enumerate(claims, start=1):
        body = CLAIM_NO_RE.sub("", raw, count=1).strip()
        texts[index] = body
        dependent = bool(re.match(r"\s*(?:根据|如|按照)权利要求", body))
        refs = parse_references(body, limit=None)
        if dependent:
            parents[index] = refs
        else:
            independent.append(index)
        for bad in sorted({ref for ref in refs if ref <= 0 or ref > len(claims)}):
            report.error("C26", f"权利要求{index}", f"引用的权利要求{bad}越界（有效范围为1–{len(claims)}）。")

    subjects = {index: claim_subject(texts[index], index in parents) for index in texts}
    method_claims = {
        index for index in texts if category(subjects.get(index, "")) == "方法"
    }
    for index in sorted(texts):
        # C27 applies to independent carrier claims only. A dependent device /
        # medium / program-product claim may legitimately refer to the same
        # category's preceding claim.
        if index in parents:
            continue
        if category(subjects.get(index, "")) not in CARRIER_CATEGORIES:
            continue
        refs = parse_references(texts[index], limit=None)
        if not refs:
            continue
        if not any(ref in method_claims for ref in refs):
            report.error("C27", f"权利要求{index}",
                         f"主题为“{subjects.get(index, '')}”的权利要求引用范围{refs}中不含方法权利要求；"
                         "电子设备/存储介质/程序产品权利要求应引用方法权利要求。")

    if "module_map" in notes:
        module_map = notes.get("module_map")
        if not isinstance(module_map, list):
            report.warn("C28", "notes.module_map", "module_map 应为列表。")
        elif not module_map:
            report.warn("C28", "notes.module_map", "module_map 为空，模块—步骤映射不全。")
        else:
            desc_norm = normalize_text(description_text(data))
            claim1 = claims[0] if claims else ""
            claim1_norm = normalize_text(claim1)
            mapped: dict[int, set[str]] = {}
            for index, item in enumerate(module_map, start=1):
                where = f"notes.module_map[{index}]"
                if not isinstance(item, dict):
                    report.warn("C28", where, "映射条目应为对象（claim/module/step 或 feature）。")
                    continue
                claim_no = as_claim_int(item.get("claim"))
                module = str(item.get("module") or "").strip()
                step = str(item.get("step") or "").strip()
                feature = str(item.get("feature") or "").strip()
                if claim_no is None or claim_no < 1 or claim_no > len(claims):
                    report.warn("C28", where, "claim 缺失或越界，无法确定对应的装置权利要求。")
                if not module:
                    report.warn("C28", where, "缺少 module，映射不全。")
                if not step and not feature:
                    report.warn("C28", where, "缺少 step 或 feature，映射不全。")
                if module and claim_no is not None and 1 <= claim_no <= len(claims):
                    claim_norm = normalize_text(texts.get(claim_no, ""))
                    module_norm = normalize_text(module)
                    if module_norm not in claim_norm:
                        report.warn("C28", where, f"模块“{module}”未出现在权利要求{claim_no}中。")
                    mapped.setdefault(claim_no, set()).add(module_norm)
                if step and claims:
                    if step not in claim1 and step not in description_text(data):
                        report.warn("C28", where, f"步骤“{step}”未在权利要求1或说明书中出现。")
                if feature:
                    feature_norm = normalize_text(feature)
                    if feature_norm not in claim1_norm and feature_norm not in desc_norm:
                        report.warn("C28", where, f"特征“{feature[:30]}”未在权利要求1或说明书中出现。")
            mapped_all = {name for values in mapped.values() for name in values}
            for claim_no, module_norm_set in mapped.items():
                modules = {
                    name for name in _extract_module_names(texts.get(claim_no, ""), mapped_all)
                    if name not in GENERIC_MODULES
                }
                missing = sorted(name for name in modules if normalize_text(name) not in module_norm_set)
                if missing:
                    report.warn("C28", "notes.module_map",
                                f"映射不全：权利要求{claim_no}的模块“{'、'.join(missing)}”未映射。")

    if len(independent) > 1 and not _has_content(notes.get("claim_plan")) and not _has_content(notes.get("unity")):
        report.warn("C29", "权利要求书", f"存在{len(independent)}项独立权利要求，但 notes.claim_plan 与 notes.unity "
                    "均未说明布局或单一性理由。")


def check_claim_scope(data: dict[str, Any], claims: list[str], report: Report) -> None:
    """Heuristics for over-narrow or implementation-bound claims (warnings only)."""
    if not claims:
        return
    for i, raw in enumerate(claims, start=1):
        body = CLAIM_NO_RE.sub("", raw, count=1)
        idents = sorted({m.group(0) for m in CODE_IDENT_RE.finditer(body)})
        if idents:
            report.warn("C20", f"权利要求{i}", f"出现代码字段/变量名（{'、'.join(idents[:4])}）；权利要求宜写其技术含义，"
                        "具体字段名放到具体实施方式。")
        for hit in NEGATIVE_RE.finditer(body):
            before, after = body[max(0, hit.start() - 25): hit.start()], body[hit.end(): hit.end() + 30]
            if re.search(r"当|若|如果|在[^，；]*情况下", before) and re.search(r"时|情况下", after):
                continue  # a condition ("当……不包括视频时"), not a negative limitation
            snippet = body[max(0, hit.start() - 10): hit.end() + 12]
            report.warn("C21", f"权利要求{i}", f"否定性限定“{hit.group(0)}”：…{snippet}…；只有当“不具备该特征”本身是"
                        "论文所述的技术贡献时才写入权利要求，否则放在实施方式中说明。")
            break
    first = CLAIM_NO_RE.sub("", claims[0], count=1)
    length = visible_len(first)
    if length > 600:
        report.warn("C23", "权利要求1", f"共{length}字。较长的独立权利要求往往写入了实施例层面的细节；请逐项确认每个特征"
                    "都是解决技术问题所必需的，其余移入从属权利要求。")
    for segment in re.split(r"[，,；;：:。]", first):
        items = segment.count("、")
        if re.search(r"至少一|任一|任意一|之一|或者|其中一", segment):
            continue  # alternatives broaden the claim; they do not add limitations
        if items >= 3:
            report.warn("C22", "权利要求1", f"含{items + 1}项并列列举：“{segment[:40]}…”；确认每一项都是必要技术特征，"
                        "否则在权利要求1中保留上位表述，把完整列举移入从属权利要求。")


def check_dependent_granularity(claims: list[str], report: Report) -> None:
    """Warn when a dependent claim seems to bundle several separable mechanisms."""
    for i, raw in enumerate(claims, start=1):
        body = CLAIM_NO_RE.sub("", raw, count=1)
        if not re.match(r"\s*(?:根据|如|按照)权利要求", body):
            continue
        feature = body.split("其特征在于", 1)[-1]
        clauses = [c for c in re.split(r"；|;", feature) if len(re.sub(r"\s", "", c)) > 15]
        if len(clauses) >= 4 and visible_len(feature) > 300:
            report.warn("C24", f"权利要求{i}", f"含{len(clauses)}个较长的并列子句（{visible_len(feature)}字），可能合并了多个可分别作为"
                        "后备的机制；若各子机制能各自解决问题，拆成多项从属权利要求（可相互引用形成层次）。")


def check_strength(data: dict[str, Any], claims: list[str], report: Report) -> None:
    """Absolute wording must be backed by the paper's evidence."""
    for i, raw in enumerate(claims, start=1):
        hit = ABSOLUTE_RE.search(raw)
        if hit:
            report.warn("C25", f"权利要求{i}", f"绝对化措辞“{hit.group(0)}”；保持论文原有的强度（如“要求……通过检查后才接受”），"
                        "不要写成“保证/杜绝”，除非论文有直接证据。")
    desc = data.get("description") if isinstance(data.get("description"), dict) else {}
    effects = "\n".join(as_paragraphs(desc.get("invention_content")))
    hits = sorted({m.group(0) for m in ABSOLUTE_RE.finditer(effects)})
    if hits:
        report.warn("C25", "说明书/发明内容", f"有益效果中出现绝对化措辞（{'、'.join(hits)}），请核对论文证据强度。")


def check_sufficiency_audit(data: dict[str, Any], report: Report) -> None:
    notes = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    audit = notes.get("sufficiency")
    if not isinstance(audit, list) or not audit:
        report.warn("S03", "notes.sufficiency", "未做充分公开核查：请对权利要求1及主要从属权利要求的每个特征，核对输入输出形式、判定准则、"
                    "失败处理和参数是否已在说明书中写明，缺失项进入交接清单。")
        return
    for item in audit:
        if isinstance(item, dict) and str(item.get("status", "")).lower() in {"gap", "缺失", "待补充"} and not item.get("missing"):
            report.warn("S04", "notes.sufficiency", f"核查项“{str(item.get('feature', ''))[:20]}”标为缺失，但未写明缺少什么。")


def has_loop_or_decision(fig: dict[str, Any]) -> bool:
    if any(str(n.get("shape")) == "decision" for n in fig.get("nodes", [])):
        return True
    adjacency: dict[str, list[str]] = {}
    for edge in fig.get("edges", []):
        adjacency.setdefault(edge["from"], []).append(edge["to"])
    state: dict[str, int] = {}

    def dfs(u: str) -> bool:
        state[u] = 1
        for v in adjacency.get(u, []):
            if state.get(v) == 1 or (not state.get(v) and dfs(v)):
                return True
        state[u] = 2
        return False

    return any(not state.get(u) and dfs(u) for u in list(adjacency))


def check_mechanism_drawn(data: dict[str, Any], claims: list[str], report: Report) -> None:
    figures, _ = normalize_drawings(data)
    if not figures:
        return
    text = "\n".join(claims)
    hit = LOOP_TEXT_RE.search(text)
    if hit and not any(has_loop_or_decision(f) for f in figures):
        report.warn("F10", "说明书附图", f"权利要求中有校验/修订/迭代类机制（“{hit.group(0)}”），但附图中没有判断框或回环。"
                    "请在流程图中画出失败返回、重试或依赖复核路径，不要只画成功时的线性主路径。")


def run_checks(data: dict[str, Any]) -> Report:
    report = Report()
    claims = check_claims(data, report)
    check_name_and_abstract(data, claims, report)
    check_description(data, report)
    check_figures(data, report)
    check_support_and_gaps(data, claims, report)
    check_support_details(data, claims, report)
    check_brief_mode(data, report)
    check_term_glossary(data, claims, report)
    check_disclosure(data, report)
    check_claim_layout(data, claims, report)
    check_claim_scope(data, claims, report)
    check_dependent_granularity(claims, report)
    check_strength(data, claims, report)
    check_mechanism_drawn(data, claims, report)
    check_sufficiency_audit(data, report)
    data.pop("_independent_claims", None)
    data.pop("_source_text", None)
    for key in ("_brief", "_brief_error", "_brief_given", "_source_given", "_source_bytes", "_cli"):
        data.pop(key, None)
    return report


def format_report(report: Report) -> str:
    lines = [f"检查结果：{report.errors} 个错误，{report.warnings} 个警告"]
    for level in ("ERROR", "WARN", "INFO"):
        for item in report.items:
            if item["level"] == level:
                lines.append(f"[{level}] {item['code']} {item['where']}: {item['message']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check a patent content JSON for formal defects.")
    parser.add_argument("input", type=Path)
    parser.add_argument("--json", type=Path, help="Also write the report as JSON.")
    parser.add_argument("--source", type=Path,
                        help="Optional source text; paper text for paper mode, invention_brief.md for brief mode. "
                             "Enables the S11 quote check for v2 support_map entries.")
    parser.add_argument("--brief", type=Path,
                        help="Frozen invention_brief.json for source_type=invention_brief; verifies the reference, "
                             "hash, confirmation and section-11 handoff.")
    args = parser.parse_args()
    try:
        data = read_json(args.input)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.input}: {exc}", file=sys.stderr)
        return 2
    data["_cli"] = True
    data["_brief_given"] = bool(args.brief)
    data["_source_given"] = bool(args.source)
    if args.brief:
        try:
            data["_brief"] = read_json(args.brief)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            data["_brief_error"] = f"无法读取 --brief {args.brief}：{exc}"
    if args.source:
        try:
            raw = args.source.read_bytes()
            data["_source_bytes"] = raw
            data["_source_text"] = raw.decode("utf-8-sig")
        except (OSError, UnicodeError) as exc:
            print(f"ERROR: cannot read source text {args.source}: {exc}", file=sys.stderr)
            return 2
    report = run_checks(data)
    print(format_report(report))
    if args.json:
        args.json.write_text(json.dumps({"errors": report.errors, "warnings": report.warnings, "items": report.items},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
