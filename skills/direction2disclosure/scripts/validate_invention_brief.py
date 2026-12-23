#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a direction2disclosure invention brief (JSON + Markdown).

Checks the 11-section contract, metadata, provenance and evidence rules,
effect statuses, confirmations, proposal/frozen consistency, frozen minimums
and (when a Markdown file is supplied or found next to the JSON) the SHA-256
and section headings of the human-readable brief.

Standard library only.

Usage:
    python validate_invention_brief.py BRIEF.json [--md BRIEF.md] [--json REPORT.json]

Exit codes: 0 valid (warnings allowed), 1 validation errors, 2 unreadable input.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = "1.0"
SOURCE_TYPE = "invention_brief"

SECTION_KEYS = [
    "1_direction_and_problem",
    "2_search_scope_and_candidates",
    "3_baseline_and_limitations",
    "4_candidate_designs",
    "5_selected_design_and_modules",
    "6_evidence",
    "7_new_combination_and_hypotheses",
    "8_feasibility_dependencies_and_validation",
    "9_prior_art_and_inventiveness_risk",
    "10_contributions_and_confirmations",
    "11_open_items_and_next_steps",
]
SECTION_TITLES = [
    "方向与问题",
    "检索范围与候选",
    "基准与局限",
    "候选设计矩阵",
    "选定设计与模块",
    "出处与证据",
    "新组合与假设",
    "可行性、依赖与验证计划",
    "现有技术与创造性风险",
    "贡献归属与确认",
    "待补充、开放问题与下一步",
]

STATUSES = {"proposal_only", "frozen_for_drafting"}
PROVENANCE = {"paper_known", "new_combination", "proposed", "user_unpublished", "to_verify"}
EFFECT_STATUSES = {"已验证", "预期", "待验证"}
PUBLIC_STATUSES = {"not_public", "under_review", "public", "unknown"}
EVENT_TYPES = {
    "arxiv", "preprint", "journal", "conference", "proceedings", "code",
    "talk", "poster", "thesis", "project_page", "other",
}
CONTRIBUTION_SOURCES = {"paper", "user", "agent_proposed"}
AI_INVENTOR_RE = re.compile(r"\bAI\b|人工智能|大模型|GPT|ChatGPT|Claude|Copilot|算法模型", re.IGNORECASE)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLAIM_TEXT_RE = re.compile(r"^\s*\d+\s*[.．、].*其特征在于", re.DOTALL)
QUOTE_MAX = 240

FROZEN_MIN_ABSTRACTS = 20
FROZEN_MIN_FULL_TEXTS = 4
FROZEN_MIN_PATENT_QUERIES = 2
FROZEN_MAX_PATENT_QUERIES = 3
FROZEN_MIN_PATENT_DOCUMENTS = 3
FROZEN_MAX_PATENT_DOCUMENTS = 5
FROZEN_MIN_CANDIDATES = 2
FROZEN_MAX_CANDIDATES = 3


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
        return sum(1 for item in self.items if item["level"] == "ERROR")

    @property
    def warnings(self) -> int:
        return sum(1 for item in self.items if item["level"] == "WARN")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value.strip()):
        return False
    try:
        _dt.date.fromisoformat(value.strip())
    except ValueError:
        return False
    return True


def _iter_dicts(value: Any) -> Iterator[dict[str, Any]]:
    """Yield every dict nested in a JSON value (including the value itself)."""
    stack = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            yield current
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)


def _ids(items: Any) -> list[str]:
    result: list[str] = []
    for item in _as_list(items):
        if isinstance(item, dict):
            identifier = _text(item.get("id"))
            if identifier:
                result.append(identifier)
    return result


def _check_unique(values: list[str], where: str, report: Report) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            report.error("S05", where, f"ID 重复：{value}。")
        seen.add(value)


def _check_public_status_any(value: Any, where: str, report: Report, required: bool) -> None:
    if value is None:
        if required:
            report.error("S04", where, "缺少公开状态。")
        return
    if isinstance(value, str):
        if value not in PUBLIC_STATUSES:
            report.error("S04", where, f"公开状态非法：{value!r}；应为 {'/'.join(sorted(PUBLIC_STATUSES))}。")
        return
    if not isinstance(value, dict):
        report.error("S04", where, "公开状态应为对象或状态字符串。")
        return
    status = value.get("status")
    if status not in PUBLIC_STATUSES:
        report.error("S04", where, f"公开状态 status 非法：{status!r}；应为 {'/'.join(sorted(PUBLIC_STATUSES))}。")
    events = value.get("events")
    if events is not None and not isinstance(events, list):
        report.error("S04", where, "events 应为数组。")
        events = []
    events = events or []
    if status == "public" and not events:
        report.error("S04", where, "status=public 但未列出任何公开事件。")
    for index, event in enumerate(events, start=1):
        event_where = f"{where}.events[{index}]"
        if not isinstance(event, dict):
            report.error("S04", event_where, "公开事件应为对象。")
            continue
        event_type = event.get("type")
        if event_type not in EVENT_TYPES:
            report.error("S04", event_where, f"公开事件类型非法：{event_type!r}。")
        if not _valid_date(event.get("date")):
            report.error("S04", event_where, "公开事件缺少有效日期（YYYY-MM-DD）。")


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def check_metadata(data: dict[str, Any], report: Report) -> None:
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        report.error("M01", "schema_version", f"应为 {SCHEMA_VERSION!r}，当前为 {version!r}。")
    if data.get("source_type") != SOURCE_TYPE:
        report.error("M01", "source_type", f"应为 {SOURCE_TYPE!r}。")
    slug = _text(data.get("slug"))
    if not slug:
        report.error("M01", "slug", "缺少 slug。")
    elif not SLUG_RE.match(slug):
        report.error("M01", "slug", f"slug 应为小写字母/数字/连字符：{slug!r}。")
    for field in ("title", "language"):
        if not _text(data.get(field)):
            report.error("M01", field, f"缺少 {field}。")
    status = data.get("status")
    if status not in STATUSES:
        report.error("M01", "status", f"应为 proposal_only 或 frozen_for_drafting，当前为 {status!r}。")
    version_value = data.get("version")
    if not _is_int(version_value) or version_value < 1:
        report.error("M01", "version", "version 应为 ≥1 的整数。")
    supersedes = data.get("supersedes")
    if supersedes is not None:
        if not isinstance(supersedes, dict):
            report.error("M01", "supersedes", "supersedes 应为 null 或包含 version/sha256 的对象。")
        else:
            if not _is_int(supersedes.get("version")) or supersedes.get("version") < 1:
                report.error("M01", "supersedes.version", "supersedes.version 应为 ≥1 的整数。")
            if not SHA256_RE.match(_text(supersedes.get("sha256"))):
                report.error("M01", "supersedes.sha256", "supersedes.sha256 应为 64 位小写十六进制。")

    checkpoints = data.get("checkpoints")
    if not isinstance(checkpoints, dict):
        report.error("M02", "checkpoints", "checkpoints 应为包含 cp1–cp4 的对象。")
    else:
        for name in ("cp1", "cp2", "cp3", "cp4"):
            checkpoint = checkpoints.get(name)
            if not isinstance(checkpoint, dict):
                report.error("M02", f"checkpoints.{name}", "缺少确认点对象。")
                continue
            confirmed = checkpoint.get("confirmed")
            if not isinstance(confirmed, bool):
                report.error("M02", f"checkpoints.{name}.confirmed", "confirmed 应为布尔值。")
            elif confirmed and not _valid_date(checkpoint.get("confirmed_at")):
                report.error("M02", f"checkpoints.{name}.confirmed_at",
                             "已确认的检查点需要有效日期（YYYY-MM-DD）。")
        if status == "frozen_for_drafting":
            for name in ("cp1", "cp2", "cp3", "cp4"):
                checkpoint = checkpoints.get(name)
                if not isinstance(checkpoint, dict) or checkpoint.get("confirmed") is not True:
                    report.error("F02", f"checkpoints.{name}", "frozen_for_drafting 需要 CP1–CP4 全部确认。")
        elif status == "proposal_only":
            cp4 = checkpoints.get("cp4")
            if isinstance(cp4, dict) and cp4.get("confirmed") is True:
                report.error("F03", "checkpoints.cp4", "proposal_only 不得确认 CP4。")

    frozen_at = data.get("frozen_at")
    sha = data.get("sha256")
    if status == "frozen_for_drafting":
        if not _valid_date(frozen_at):
            report.error("F04", "frozen_at", "frozen_for_drafting 需要有效 frozen_at（YYYY-MM-DD）。")
        if not SHA256_RE.match(_text(sha)):
            report.error("F04", "sha256", "frozen_for_drafting 需要 64 位小写十六进制 sha256。")
    elif status == "proposal_only":
        if frozen_at not in (None, ""):
            report.error("F03", "frozen_at", "proposal_only 不得填写 frozen_at。")
        if sha not in (None, ""):
            report.error("F03", "sha256", "proposal_only 不得填写 sha256。")
        if not _valid_date(frozen_at) and frozen_at not in (None, ""):
            report.error("F03", "frozen_at", "frozen_at 应为 null。")

    sections = data.get("sections")
    if not isinstance(sections, dict):
        report.error("M02", "sections", "sections 应为包含 11 个章节的对象。")
        return
    for key in SECTION_KEYS:
        if key not in sections:
            report.error("M02", f"sections.{key}", "缺少该章节。")
        elif not isinstance(sections.get(key), dict):
            report.error("M02", f"sections.{key}", "章节应为对象。")


# ---------------------------------------------------------------------------
# Provenance and effects (apply wherever a field appears)
# ---------------------------------------------------------------------------

def check_provenance(data: dict[str, Any], report: Report) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    evidence_ids = set(_ids(_section(sections, "6_evidence").get("items")))
    for section_key, section in sections.items():
        if not isinstance(section, dict):
            continue
        for index, item in enumerate(_iter_dicts(section)):
            provenance = item.get("provenance")
            if provenance is None:
                continue
            where = f"sections.{section_key}"
            if not isinstance(provenance, str) or provenance not in PROVENANCE:
                report.error("P01", where, f"来源类别非法：{provenance!r}；应为 "
                             f"{'/'.join(sorted(PROVENANCE))}。")
                continue
            evidence_refs = [str(value).strip() for value in _as_list(item.get("evidence_ids"))
                             if str(value).strip()]
            based_on = [str(value).strip() for value in _as_list(item.get("based_on"))
                        if str(value).strip()]
            for ref in evidence_refs + based_on:
                if evidence_ids and ref not in evidence_ids:
                    report.error("P05", where, f"引用了不存在的证据 ID：{ref}。")
            if provenance == "paper_known":
                if not evidence_refs and not _text(item.get("citation")):
                    report.error("P02", where, "paper_known 需要证据引用（evidence_ids 或 citation）。")
            elif provenance == "new_combination":
                if len(based_on or evidence_refs) < 2:
                    report.error("P02", where,
                                 "new_combination 需要至少两条 based_on/evidence_ids 支撑。")
            elif provenance in {"proposed", "to_verify"}:
                if not _text(item.get("verification")):
                    report.error("P03", where, f"{provenance} 需要 verification 验证方法。")
            elif provenance == "user_unpublished":
                if item.get("confirmed_by_user") is not True:
                    report.error("P04", where, "user_unpublished 需要 confirmed_by_user=true。")


def check_effects(data: dict[str, Any], report: Report) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    for section_key, section in sections.items():
        if not isinstance(section, dict):
            continue
        for item in _iter_dicts(section):
            if "effect_status" not in item:
                continue
            status = item.get("effect_status")
            where = f"sections.{section_key}"
            if status not in EFFECT_STATUSES:
                report.error("P06", where, f"effect_status 非法：{status!r}；应为 已验证/预期/待验证。")
                continue
            if status == "已验证":
                evidence_refs = [value for value in _as_list(item.get("evidence_ids")) if value]
                if not evidence_refs and not _text(item.get("citation")):
                    report.error("P06", where, "已验证效果需要证据（evidence_ids 或 citation）。")
                if item.get("provenance") in {"proposed", "to_verify"}:
                    report.error("P06", where, "proposed/to_verify 的工作不能标为已验证。")


def check_no_complete_claims(data: dict[str, Any], report: Report) -> None:
    if "claims" in data or "full_claims" in data:
        report.error("S06", "claims", "交底书不得包含完整权利要求（claims/full_claims）。")
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    selected = _section(sections, "5_selected_design_and_modules")
    if "claims" in selected or "full_claims" in selected:
        report.error("S06", "sections.5_selected_design_and_modules.claims", "第 5 节不得包含完整权利要求。")
    for item in _iter_dicts(selected):
        for value in item.values():
            if isinstance(value, str) and CLAIM_TEXT_RE.match(value):
                report.error("S06", "sections.5_selected_design_and_modules",
                             "第 5 节出现完整的“权利要求1……”文本；只列简要发明点与保护主题。")


# ---------------------------------------------------------------------------
# Section checks
# ---------------------------------------------------------------------------

def _section(sections: dict[str, Any], key: str) -> dict[str, Any]:
    value = sections.get(key)
    return value if isinstance(value, dict) else {}


def _check_limitations(sections: dict[str, Any], report: Report, frozen: bool) -> set[str]:
    limitations = _section(sections, "3_baseline_and_limitations").get("limitations")
    if limitations is None:
        if frozen:
            report.error("S03", "sections.3_baseline_and_limitations.limitations", "缺少基准局限。")
        return set()
    if not isinstance(limitations, list):
        report.error("S03", "sections.3_baseline_and_limitations.limitations", "limitations 应为数组。")
        return set()
    if frozen and not limitations:
        report.error("S03", "sections.3_baseline_and_limitations.limitations", "至少需要一条基准局限。")
    for item in limitations:
        if not isinstance(item, dict) or not _text(item.get("id")) or not _text(item.get("description")):
            report.error("S03", "sections.3_baseline_and_limitations.limitations",
                         "每条局限需要 id 和 description。")
    ids = _ids(limitations)
    _check_unique(ids, "sections.3_baseline_and_limitations.limitations", report)
    return set(ids)


def check_section1(data: dict[str, Any], report: Report) -> None:
    section = _section(data.get("sections") if isinstance(data.get("sections"), dict) else {},
                       "1_direction_and_problem")
    for field in ("direction", "problem"):
        if not _text(section.get(field)):
            report.error("S01", f"sections.1_direction_and_problem.{field}", f"缺少 {field}。")


def check_section2(data: dict[str, Any], report: Report, frozen: bool) -> None:
    section = _section(data.get("sections") if isinstance(data.get("sections"), dict) else {},
                       "2_search_scope_and_candidates")
    venues = section.get("venues")
    if frozen and not (isinstance(venues, list) and any(_text(value) for value in venues)):
        report.error("S02", "sections.2_search_scope_and_candidates.venues", "frozen brief 需要记录检索 venue。")
    queries = section.get("queries")
    if queries is not None and not isinstance(queries, list):
        report.error("S02", "sections.2_search_scope_and_candidates.queries", "queries 应为数组。")
    queries = queries or []
    if frozen and not queries:
        report.error("S02", "sections.2_search_scope_and_candidates.queries", "frozen brief 需要记录检索式。")
    for query in queries:
        if not isinstance(query, dict) or not _text(query.get("query")):
            report.error("S02", "sections.2_search_scope_and_candidates.queries",
                         "每条检索记录需要 query。")
        elif query.get("date") is not None and not _valid_date(query.get("date")):
            report.error("S02", "sections.2_search_scope_and_candidates.queries",
                         "检索记录 date 应为 YYYY-MM-DD。")
    screened = section.get("screened_abstracts")
    read = section.get("full_texts_read")
    if frozen:
        if not _is_int(screened) or screened < FROZEN_MIN_ABSTRACTS:
            report.error("S02", "sections.2_search_scope_and_candidates.screened_abstracts",
                         f"frozen brief 至少筛选 {FROZEN_MIN_ABSTRACTS} 篇摘要（当前 {screened!r}）。")
        if not _is_int(read) or read < FROZEN_MIN_FULL_TEXTS:
            report.error("S02", "sections.2_search_scope_and_candidates.full_texts_read",
                         f"frozen brief 至少精读 {FROZEN_MIN_FULL_TEXTS} 篇全文（当前 {read!r}）。")
    pool = section.get("candidate_pool")
    if frozen and not (isinstance(pool, list) and pool):
        report.error("S02", "sections.2_search_scope_and_candidates.candidate_pool",
                     "frozen brief 需要候选池。")
    baseline_id = _text(section.get("baseline_id"))
    if frozen and not baseline_id:
        report.error("S02", "sections.2_search_scope_and_candidates.baseline_id", "frozen brief 需要 baseline_id。")
    if isinstance(pool, list) and baseline_id and _ids(pool) and baseline_id not in _ids(pool):
        report.error("S02", "sections.2_search_scope_and_candidates.baseline_id",
                     f"baseline_id {baseline_id} 不在 candidate_pool 中。")


def check_section3(data: dict[str, Any], report: Report, frozen: bool) -> set[str]:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "3_baseline_and_limitations")
    baseline = section.get("baseline")
    if baseline is None or not isinstance(baseline, dict):
        if frozen:
            report.error("S03", "sections.3_baseline_and_limitations.baseline", "缺少基准。")
    else:
        if not _text(baseline.get("title")):
            report.error("S03", "sections.3_baseline_and_limitations.baseline.title", "缺少基准标题。")
        if not _text(baseline.get("citation")):
            report.error("S03", "sections.3_baseline_and_limitations.baseline.citation", "缺少基准引用。")
        _check_public_status_any(baseline.get("public_status"),
                                 "sections.3_baseline_and_limitations.baseline.public_status",
                                 report, required=frozen)
    return _check_limitations(sections, report, frozen)


def check_section4(data: dict[str, Any], report: Report, frozen: bool,
                   limitation_ids: set[str]) -> set[str]:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "4_candidate_designs")
    candidates = section.get("candidates")
    if candidates is None:
        if frozen:
            report.error("S04", "sections.4_candidate_designs.candidates", "缺少候选设计。")
        return set()
    if not isinstance(candidates, list):
        report.error("S04", "sections.4_candidate_designs.candidates", "candidates 应为数组。")
        return set()
    if frozen and not (FROZEN_MIN_CANDIDATES <= len(candidates) <= FROZEN_MAX_CANDIDATES):
        report.error("S04", "sections.4_candidate_designs.candidates",
                     f"frozen brief 需要 {FROZEN_MIN_CANDIDATES}–{FROZEN_MAX_CANDIDATES} 个候选（当前 {len(candidates)}）。")
    for item in candidates:
        if not isinstance(item, dict):
            report.error("S04", "sections.4_candidate_designs.candidates", "候选应为对象。")
            continue
        where = f"sections.4_candidate_designs[{_text(item.get('id')) or '?'}]"
        for field in ("id", "name", "mechanism", "integration", "non_stitching_rationale"):
            if not _text(item.get(field)):
                report.error("S04", where, f"缺少 {field}。")
        if not _text(item.get("provenance")):
            report.error("S04", where, "缺少 provenance。")
        limitations = item.get("baseline_limitations")
        single = _text(item.get("baseline_limitation"))
        refs = [str(value).strip() for value in _as_list(limitations) if str(value).strip()]
        if single:
            refs.append(single)
        if frozen and not refs:
            report.error("S04", where, "候选需要 baseline_limitations。")
        for ref in refs:
            if limitation_ids and ref not in limitation_ids:
                report.error("S04", where, f"引用了不存在的局限 ID：{ref}。")
        matrix = item.get("innovation_matrix")
        if frozen and not (isinstance(matrix, list) and matrix):
            report.error("S04", where, "缺少 innovation_matrix。")
        if frozen and not _text(item.get("mechanism_source")) and not _as_list(item.get("evidence_ids")):
            report.error("S04", where, "候选需要 mechanism_source 或 evidence_ids。")
    ids = _ids(candidates)
    _check_unique(ids, "sections.4_candidate_designs.candidates", report)
    return set(ids)


def check_section5(data: dict[str, Any], report: Report, frozen: bool, candidate_ids: set[str]) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "5_selected_design_and_modules")
    selected = _text(section.get("selected_candidate"))
    if frozen and not selected:
        report.error("S05", "sections.5_selected_design_and_modules.selected_candidate", "缺少选定候选。")
    if selected and candidate_ids and selected not in candidate_ids:
        report.error("S05", "sections.5_selected_design_and_modules.selected_candidate",
                     f"selected_candidate {selected} 不在候选列表中。")
    if frozen and not _text(section.get("selection_rationale")):
        report.error("S05", "sections.5_selected_design_and_modules.selection_rationale", "缺少选型理由。")
    invention_points = section.get("invention_points")
    if frozen and not (isinstance(invention_points, list) and invention_points):
        report.error("S05", "sections.5_selected_design_and_modules.invention_points", "缺少发明点。")
    for item in _as_list(invention_points):
        if not isinstance(item, dict):
            report.error("S05", "sections.5_selected_design_and_modules.invention_points", "发明点应为对象。")
            continue
        if not _text(item.get("id")) or not _text(item.get("text")):
            report.error("S05", "sections.5_selected_design_and_modules.invention_points", "发明点需要 id 和 text。")
        if not _text(item.get("provenance")):
            report.error("S05", f"sections.5_selected_design_and_modules.invention_points[{_text(item.get('id')) or '?'}]",
                         "缺少 provenance。")
    modules = section.get("modules")
    if frozen and not (isinstance(modules, list) and modules):
        report.error("S05", "sections.5_selected_design_and_modules.modules", "缺少模块。")
    for item in _as_list(modules):
        if not isinstance(item, dict):
            report.error("S05", "sections.5_selected_design_and_modules.modules", "模块应为对象。")
            continue
        if not _text(item.get("id")) or not _text(item.get("name")):
            report.error("S05", "sections.5_selected_design_and_modules.modules", "模块需要 id 和 name。")
        if not _text(item.get("provenance")):
            report.error("S05", f"sections.5_selected_design_and_modules.modules[{_text(item.get('id')) or '?'}]",
                         "缺少 provenance。")
    subjects = section.get("protection_subjects")
    if frozen and not (isinstance(subjects, list) and any(_text(value) for value in subjects)):
        report.error("S05", "sections.5_selected_design_and_modules.protection_subjects",
                     "缺少可能的保护主题（方法/系统/存储介质）。")
    _check_unique(_ids(invention_points), "sections.5_selected_design_and_modules.invention_points", report)
    _check_unique(_ids(modules), "sections.5_selected_design_and_modules.modules", report)


def check_section6(data: dict[str, Any], report: Report, frozen: bool) -> set[str]:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "6_evidence")
    items = section.get("items")
    if items is None:
        if frozen:
            report.error("S06", "sections.6_evidence.items", "缺少证据表。")
        return set()
    if not isinstance(items, list):
        report.error("S06", "sections.6_evidence.items", "items 应为数组。")
        return set()
    if frozen and not items:
        report.error("S06", "sections.6_evidence.items", "frozen brief 至少需要一条证据。")
    for item in items:
        if not isinstance(item, dict):
            report.error("S06", "sections.6_evidence.items", "证据应为对象。")
            continue
        identifier = _text(item.get("id"))
        where = f"sections.6_evidence[{identifier or '?'}]"
        for field in ("id", "title", "location", "provenance"):
            if not _text(item.get(field)):
                report.error("S06", where, f"缺少 {field}。")
        item_type = item.get("type")
        if item_type not in {"paper", "patent", "web", "code", "other"}:
            report.error("S06", where, f"type 非法：{item_type!r}。")
        if frozen and not _valid_date(item.get("accessed")):
            report.error("S06", where, "需要有效 accessed（YYYY-MM-DD）。")
        if item_type == "paper" and not _text(item.get("citation")):
            report.error("S06", where, "paper 类型证据需要 citation。")
        if item_type in {"web", "code"} and not _text(item.get("url")):
            report.error("S06", where, f"{item_type} 类型证据需要 url。")
        quote = _text(item.get("quote"))
        if len(quote) > QUOTE_MAX:
            report.error("S06", where, f"原文摘录过长（{len(quote)} 字符，上限 {QUOTE_MAX}）；只保留短摘录。")
        if item.get("public_status") is not None:
            _check_public_status_any(item.get("public_status"), f"{where}.public_status", report, required=False)
        if frozen and not _text(item.get("citation")) and not _text(item.get("url")) and not _text(item.get("doi")):
            report.error("S06", where, "证据需要 citation、url 或 doi。")
    ids = _ids(items)
    _check_unique(ids, "sections.6_evidence.items", report)
    return set(ids)


def check_section7(data: dict[str, Any], report: Report, frozen: bool) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "7_new_combination_and_hypotheses")
    if frozen and not _text(section.get("combination")):
        report.error("S07", "sections.7_new_combination_and_hypotheses.combination", "缺少组合说明。")
    hypotheses = section.get("hypotheses")
    if frozen and not (isinstance(hypotheses, list) and hypotheses):
        report.error("S07", "sections.7_new_combination_and_hypotheses.hypotheses", "缺少假设。")
    for item in _as_list(hypotheses):
        if not isinstance(item, dict):
            report.error("S07", "sections.7_new_combination_and_hypotheses.hypotheses", "假设应为对象。")
            continue
        if not _text(item.get("id")) or not _text(item.get("statement")):
            report.error("S07", "sections.7_new_combination_and_hypotheses.hypotheses", "假设需要 id 和 statement。")
        if not _text(item.get("provenance")):
            report.error("S07", f"sections.7_new_combination_and_hypotheses[{_text(item.get('id')) or '?'}]",
                         "缺少 provenance。")
    _check_unique(_ids(hypotheses), "sections.7_new_combination_and_hypotheses.hypotheses", report)


def check_section8(data: dict[str, Any], report: Report, frozen: bool) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "8_feasibility_dependencies_and_validation")
    plan = section.get("validation_plan")
    if frozen and not (isinstance(plan, list) and plan):
        report.error("S08", "sections.8_feasibility_dependencies_and_validation.validation_plan",
                     "缺少最小验证计划。")
    for item in _as_list(plan):
        if not isinstance(item, dict) or not _text(item.get("id")) or not _text(item.get("method")):
            report.error("S08", "sections.8_feasibility_dependencies_and_validation.validation_plan",
                         "验证计划条目需要 id 和 method。")
    effects = section.get("effects")
    if frozen and not (isinstance(effects, list) and effects):
        report.error("S08", "sections.8_feasibility_dependencies_and_validation.effects", "缺少技术效果。")
    for item in _as_list(effects):
        if not isinstance(item, dict):
            report.error("S08", "sections.8_feasibility_dependencies_and_validation.effects", "效果应为对象。")
            continue
        if not _text(item.get("id")) or not _text(item.get("effect")):
            report.error("S08", "sections.8_feasibility_dependencies_and_validation.effects",
                         "效果需要 id 和 effect。")
        if item.get("effect_status") not in EFFECT_STATUSES:
            report.error("S08", "sections.8_feasibility_dependencies_and_validation.effects",
                         f"效果“{_text(item.get('effect'))[:20]}”缺少有效 effect_status。")
    _check_unique(_ids(plan), "sections.8_feasibility_dependencies_and_validation.validation_plan", report)
    _check_unique(_ids(effects), "sections.8_feasibility_dependencies_and_validation.effects", report)


def check_section9(data: dict[str, Any], report: Report, frozen: bool) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "9_prior_art_and_inventiveness_risk")
    search = section.get("search")
    if not isinstance(search, dict):
        if frozen:
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search", "缺少专利检索记录。")
        search = {}
    queries = search.get("queries")
    documents = search.get("documents")
    if frozen:
        if not isinstance(queries, list) or not (FROZEN_MIN_PATENT_QUERIES <= len(queries) <= FROZEN_MAX_PATENT_QUERIES):
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search.queries",
                         f"frozen brief 需要 {FROZEN_MIN_PATENT_QUERIES}–{FROZEN_MAX_PATENT_QUERIES} 组专利检索式"
                         f"（当前 {len(_as_list(queries))}）。")
        if not isinstance(documents, list) or not (FROZEN_MIN_PATENT_DOCUMENTS <= len(documents) <= FROZEN_MAX_PATENT_DOCUMENTS):
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search.documents",
                         f"frozen brief 需要 {FROZEN_MIN_PATENT_DOCUMENTS}–{FROZEN_MAX_PATENT_DOCUMENTS} 篇最接近的对比文件"
                         f"（当前 {len(_as_list(documents))}）。")
    for query in _as_list(queries):
        if not _text(query) and not (isinstance(query, dict) and _text(query.get("query"))):
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search.queries",
                         "检索式不能为空。")
    for document in _as_list(documents):
        if not isinstance(document, dict) or not (_text(document.get("title")) or _text(document.get("number"))):
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search.documents",
                         "对比文件需要 title 或 number。")
        elif not _text(document.get("url")) and not _text(document.get("number")):
            report.error("S09", "sections.9_prior_art_and_inventiveness_risk.search.documents",
                         "对比文件需要 url 或 number。")
    comparison = section.get("feature_comparison")
    if frozen and not (isinstance(comparison, list) and comparison):
        report.error("S09", "sections.9_prior_art_and_inventiveness_risk.feature_comparison",
                     "缺少特征级对比。")
    if frozen and not _text(section.get("motivation_obviousness")):
        report.error("S09", "sections.9_prior_art_and_inventiveness_risk.motivation_obviousness",
                     "缺少结合动机/显而易见性说明。")
    risk = section.get("risk_level")
    if frozen and risk not in {"低", "中", "高"}:
        report.error("S09", "sections.9_prior_art_and_inventiveness_risk.risk_level", "risk_level 应为 低/中/高。")
    if frozen and section.get("return_to_cp3") is True:
        report.error("S09", "sections.9_prior_art_and_inventiveness_risk.return_to_cp3",
                     "高风险尚未处理完（return_to_cp3=true），不能冻结。")
    if frozen and risk == "高":
        report.error("S09", "sections.9_prior_art_and_inventiveness_risk.risk_level",
                     "创造性风险为高时应回到 CP3 重新选型；解决前不能冻结。")


def check_section10(data: dict[str, Any], report: Report, status: str, frozen: bool) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "10_contributions_and_confirmations")
    contributions = section.get("contributions")
    if frozen and not (isinstance(contributions, list) and contributions):
        report.error("S10", "sections.10_contributions_and_confirmations.contributions", "缺少贡献表。")
    for item in _as_list(contributions):
        if not isinstance(item, dict):
            report.error("S10", "sections.10_contributions_and_confirmations.contributions", "贡献条目应为对象。")
            continue
        if not _text(item.get("id")) or not _text(item.get("item")):
            report.error("S10", "sections.10_contributions_and_confirmations.contributions", "贡献需要 id 和 item。")
        if item.get("source") not in CONTRIBUTION_SOURCES:
            report.error("S10", "sections.10_contributions_and_confirmations.contributions",
                         f"贡献 source 非法：{item.get('source')!r}。")
        if not _text(item.get("provenance")):
            report.error("S10", f"sections.10_contributions_and_confirmations[{_text(item.get('id')) or '?'}]",
                         "缺少 provenance。")
        if frozen and not _text(item.get("owner")):
            report.error("S10", "sections.10_contributions_and_confirmations.contributions",
                         "frozen brief 的贡献表需要 owner。")
    _check_unique(_ids(contributions), "sections.10_contributions_and_confirmations.contributions", report)

    user_papers = section.get("user_papers")
    if frozen and not isinstance(user_papers, list):
        report.error("S10", "sections.10_contributions_and_confirmations.user_papers",
                     "需要 user_papers 列表（可为空），记录用户自有论文的公开状态。")
    for paper in _as_list(user_papers):
        if not isinstance(paper, dict) or not _text(paper.get("title")):
            report.error("S10", "sections.10_contributions_and_confirmations.user_papers",
                         "用户论文需要 title。")
            continue
        _check_public_status_any(paper.get("public_status"),
                                 "sections.10_contributions_and_confirmations.user_papers",
                                 report, required=True)

    user_contribution = section.get("user_substantive_contribution")
    if not isinstance(user_contribution, dict):
        if frozen:
            report.error("S10", "sections.10_contributions_and_confirmations.user_substantive_contribution",
                         "缺少用户实质性贡献确认。")
        user_contribution = {}
    present = user_contribution.get("present")
    if frozen:
        if present is not True:
            report.error("F05", "sections.10_contributions_and_confirmations.user_substantive_contribution.present",
                         "冻结需要用户实质性贡献。")
        if user_contribution.get("confirmed") is not True:
            report.error("F05", "sections.10_contributions_and_confirmations.user_substantive_contribution.confirmed",
                         "需要用户确认其实质性贡献。")
        if not _text(user_contribution.get("description")):
            report.error("F05", "sections.10_contributions_and_confirmations.user_substantive_contribution.description",
                         "需要描述用户实质性贡献。")
        if user_contribution.get("confirmed_at") is not None and not _valid_date(user_contribution.get("confirmed_at")):
            report.error("F05", "sections.10_contributions_and_confirmations.user_substantive_contribution.confirmed_at",
                         "confirmed_at 应为 YYYY-MM-DD。")
    if status == "proposal_only" and present is True:
        report.error("F03", "sections.10_contributions_and_confirmations.user_substantive_contribution.present",
                     "proposal_only 不得声称存在用户实质性贡献；请使用 frozen_for_drafting。")

    if frozen:
        for field in ("applicant", "ownership"):
            if not _text(section.get(field)):
                report.error("F06", f"sections.10_contributions_and_confirmations.{field}", f"缺少 {field}。")
        inventors = section.get("inventors")
        if not (isinstance(inventors, list) and any(_text(value) for value in inventors)):
            report.error("F06", "sections.10_contributions_and_confirmations.inventors",
                         "需要至少一名人类发明人。")
        else:
            for inventor in inventors:
                if not _text(inventor):
                    report.error("F06", "sections.10_contributions_and_confirmations.inventors", "发明人不能为空。")
                elif AI_INVENTOR_RE.search(str(inventor)):
                    report.error("F06", "sections.10_contributions_and_confirmations.inventors",
                                 f"AI/模型不能作为发明人：{inventor!r}。")
    _check_public_status_any(section.get("self_disclosure_status"),
                             "sections.10_contributions_and_confirmations.self_disclosure_status",
                             report, required=frozen)

    confirmations = section.get("confirmations")
    if not isinstance(confirmations, dict):
        if frozen:
            report.error("F06", "sections.10_contributions_and_confirmations.confirmations", "缺少确认记录。")
    elif frozen:
        for field in ("substantive_contribution", "applicant_ownership", "inventors", "self_public_status"):
            if confirmations.get(field) is not True:
                report.error("F06", f"sections.10_contributions_and_confirmations.confirmations.{field}",
                             f"冻结需要确认 {field}。")


def check_section11(data: dict[str, Any], report: Report, frozen: bool) -> None:
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    section = _section(sections, "11_open_items_and_next_steps")
    open_items = section.get("open_items")
    if frozen and not isinstance(open_items, list):
        report.error("S11", "sections.11_open_items_and_next_steps.open_items", "需要 open_items 列表。")
    for item in _as_list(open_items):
        if not isinstance(item, dict) or not _text(item.get("id")) or not _text(item.get("item")):
            report.error("S11", "sections.11_open_items_and_next_steps.open_items", "开放项需要 id 和 item。")
            continue
        if item.get("status") not in (None, "open", "closed"):
            report.error("S11", "sections.11_open_items_and_next_steps.open_items",
                         f"status 应为 open/closed：{item.get('status')!r}。")
    _check_unique(_ids(open_items), "sections.11_open_items_and_next_steps.open_items", report)
    next_steps = section.get("next_steps")
    if frozen and not (isinstance(next_steps, list) and next_steps):
        report.error("S11", "sections.11_open_items_and_next_steps.next_steps", "缺少下一步。")


# ---------------------------------------------------------------------------
# Markdown hash and headings
# ---------------------------------------------------------------------------

def check_markdown(data: dict[str, Any], md_path: Path | None, report: Report,
                   explicit: bool) -> None:
    if md_path is None:
        if data.get("status") == "frozen_for_drafting":
            report.warn("H01", "invention_brief.md", "未找到交底书 Markdown，无法核对 sha256 与章节标题。")
        return
    try:
        raw = md_path.read_bytes()
    except OSError as exc:
        report.error("H01", str(md_path), f"无法读取 Markdown：{exc}")
        return
    if raw.startswith(b"\xef\xbb\xbf"):
        report.error("H01", str(md_path), "Markdown 不得带 UTF-8 BOM。")
    if b"\r\n" in raw or b"\r" in raw:
        report.error("H01", str(md_path), "Markdown 应使用 LF 换行，不得使用 CRLF/CR。")
    expected = _text(data.get("sha256"))
    if expected:
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            report.error("H02", "sha256", f"Markdown SHA-256 不匹配：JSON 为 {expected}，实际为 {actual}。")
    if data.get("status") == "frozen_for_drafting":
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            report.error("H01", str(md_path), f"Markdown 不是有效 UTF-8：{exc}")
            return
        for index, title in enumerate(SECTION_TITLES, start=1):
            if title not in text:
                report.error("H03", str(md_path), f"Markdown 缺少第{index}节标题“{title}”。")
        if data.get("title") and _text(data.get("title")) not in text:
            report.warn("H03", str(md_path), "Markdown 未出现交底书标题。")
    elif explicit:
        # A proposal-only draft may still be checked for headings when explicitly supplied,
        # but missing headings are only a warning at that stage.
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            report.error("H01", str(md_path), f"Markdown 不是有效 UTF-8：{exc}")
            return
        for index, title in enumerate(SECTION_TITLES, start=1):
            if title not in text:
                report.warn("H03", str(md_path), f"Markdown 尚缺第{index}节标题“{title}”。")


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def validate_brief(data: dict[str, Any], md_path: Path | None = None,
                   md_explicit: bool = False) -> Report:
    report = Report()
    if not isinstance(data, dict):
        report.error("M00", "root", "交底书 JSON 应为对象。")
        return report
    check_metadata(data, report)
    sections = data.get("sections") if isinstance(data.get("sections"), dict) else {}
    status = str(data.get("status") or "")
    frozen = status == "frozen_for_drafting"
    check_section1(data, report)
    check_section2(data, report, frozen)
    limitation_ids = check_section3(data, report, frozen)
    candidate_ids = check_section4(data, report, frozen, limitation_ids)
    check_section5(data, report, frozen, candidate_ids)
    check_section6(data, report, frozen)
    check_section7(data, report, frozen)
    check_section8(data, report, frozen)
    check_section9(data, report, frozen)
    check_section10(data, report, status, frozen)
    check_section11(data, report, frozen)
    check_provenance(data, report)
    check_effects(data, report)
    check_no_complete_claims(data, report)
    check_markdown(data, md_path, report, md_explicit)
    return report


def format_report(report: Report) -> str:
    lines = [f"交底书校验：{report.errors} 个错误，{report.warnings} 个警告"]
    for level in ("ERROR", "WARN", "INFO"):
        for item in report.items:
            if item["level"] == level:
                lines.append(f"[{level}] {item['code']} {item['where']}: {item['message']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a direction2disclosure invention brief.")
    parser.add_argument("input", type=Path, help="invention_brief.json")
    parser.add_argument("--md", type=Path, help="invention_brief.md (defaults to a sibling <stem>.md)")
    parser.add_argument("--json", type=Path, help="Also write the report as JSON.")
    args = parser.parse_args()

    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.input}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print(f"ERROR: {args.input} must contain a JSON object.", file=sys.stderr)
        return 2

    md_path: Path | None = None
    md_explicit = False
    if args.md:
        md_path = args.md
        md_explicit = True
        if not md_path.is_file():
            print(f"ERROR: cannot read {md_path}: file not found", file=sys.stderr)
            return 2
    else:
        sibling = args.input.with_suffix(".md")
        if sibling.is_file():
            md_path = sibling

    report = validate_brief(data, md_path=md_path, md_explicit=md_explicit)
    print(format_report(report))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"errors": report.errors, "warnings": report.warnings,
                                         "items": report.items}, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
