#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mechanical acceptance checks for the generated patent deliverables.

This verifies the application DOCX (and optionally the drafting-notes DOCX,
PDF and preview images) after ``generate_patent_docx.py`` has written them.
It deliberately checks structure and leakage, not the legal quality of the
text — that is the checker's and the patent attorney's job.

Exit codes:
    0 - no ERROR (WARN/INFO are reported but do not fail)
    1 - at least one ERROR
    2 - an input JSON/source file could not be read

Standard library only (zipfile, xml.etree, re).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_patent_draft import Report, format_report  # noqa: E402
from patent_common import read_json  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DC = "{http://purl.org/dc/elements/1.1/}"
PART_TITLES = ["说明书摘要", "摘要附图", "权利要求书", "说明书", "说明书附图"]
LEAK_PHRASES = ["撰写说明", "待补充材料清单", "来源论文", "材料缺口", "交底书", "invention_brief", "来源类别", "provenance"]
NOTES_SECTIONS = ["待补充材料清单", "充分公开核查"]
ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|/(?:Users|home|private|tmp|var|opt|root|mnt)/|file://)")


def _paragraph_info(paragraph: ET.Element) -> dict[str, Any]:
    text = "".join(node.text or "" for node in paragraph.iter(W + "t"))
    ppr = paragraph.find(W + "pPr")
    style = ""
    page_break = False
    if ppr is not None:
        style_node = ppr.find(W + "pStyle")
        if style_node is not None:
            style = str(style_node.get(W + "val") or "")
        break_node = ppr.find(W + "pageBreakBefore")
        if break_node is not None:
            value = str(break_node.get(W + "val") or "true").lower()
            page_break = value not in {"0", "false", "off"}
    has_drawing = paragraph.find(".//" + W + "drawing") is not None or paragraph.find(".//" + W + "pict") is not None
    return {"text": text, "style": style, "page_break": page_break, "has_drawing": has_drawing}


def load_docx(path: Path) -> tuple[list[dict[str, Any]] | None, str, str, str | None]:
    """Return (paragraphs, full_text, core_xml, error)."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if "word/document.xml" not in names:
                return None, "", "", "缺少 word/document.xml"
            document_xml = archive.read("word/document.xml")
            core_xml = archive.read("docProps/core.xml").decode("utf-8", errors="replace") if "docProps/core.xml" in names else ""
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        return None, "", "", f"不是可读的 DOCX：{exc}"
    try:
        root = ET.fromstring(document_xml)
    except ET.ParseError as exc:
        return None, "", core_xml, f"word/document.xml 解析失败：{exc}"
    body = root.find(W + "body")
    if body is None:
        return None, "", core_xml, "word/document.xml 缺少 body"
    paragraphs = [_paragraph_info(child) for child in list(body) if child.tag == W + "p"]
    full_text = "".join(node.text or "" for node in root.iter(W + "t"))
    return paragraphs, full_text, core_xml, None


def core_title(core_xml: str) -> str | None:
    if not core_xml:
        return None
    try:
        root = ET.fromstring(core_xml)
    except ET.ParseError:
        return None
    node = root.find(DC + "title")
    return (node.text or "").strip() if node is not None else None


def find_part_indices(paragraphs: list[dict[str, Any]]) -> dict[str, int | None]:
    result: dict[str, int | None] = {}
    for title in PART_TITLES:
        index = next((i for i, p in enumerate(paragraphs)
                      if p["text"].strip() == title and p["style"] == "PartTitle"), None)
        if index is None:
            index = next((i for i, p in enumerate(paragraphs) if p["text"].strip() == title), None)
        result[title] = index
    return result


def check_application_docx(path: Path, content: dict[str, Any] | None, report: Report) -> tuple[str, bool]:
    paragraphs, full_text, core_xml, error = load_docx(path)
    if error or paragraphs is None:
        report.error("G30", "DOCX", f"{path} 缺失或不可读：{error or '未知错误'}。")
        return "", False

    part_indices = find_part_indices(paragraphs)
    missing = [title for title in PART_TITLES if part_indices[title] is None]
    if missing:
        report.error("G31", "DOCX", f"申请文件缺少部分标题：{'、'.join(missing)}。")
    else:
        ordered = sorted(PART_TITLES, key=lambda title: part_indices[title] or 0)
        if ordered != PART_TITLES:
            report.error("G31", "DOCX", f"五部分标题顺序错误；应为 {' → '.join(PART_TITLES)}。")

    for phrase in LEAK_PHRASES:
        if phrase in full_text:
            report.error("G32", "DOCX", f"申请文件正文出现非申请文本“{phrase}”。")
    for phrase in ("论文", "参见图"):
        if phrase in full_text:
            report.warn("G33", "DOCX", f"申请文件正文出现“{phrase}”；请确认不是对论文或附图的引用。")
    placeholder_count = full_text.count("【待补充")
    if placeholder_count:
        report.warn("G34", "DOCX", f"申请文件含{placeholder_count}处【待补充】占位；属于合法占位，提交前仍需替换。")

    drawing_index = part_indices.get("说明书附图")
    expected_drawings = None
    if content and isinstance(content.get("drawings"), list):
        expected_drawings = len(content["drawings"])
    if drawing_index is not None and (expected_drawings is not None or any(
            p["has_drawing"] for p in paragraphs[drawing_index + 1:])):
        after = paragraphs[drawing_index + 1:]
        images = [p for p in after if p["has_drawing"]]
        text_paragraphs = [p for p in after if not p["has_drawing"] and p["text"].strip()]
        for paragraph in text_paragraphs:
            if not re.fullmatch(r"图\d+", paragraph["text"].strip()):
                report.error("G35", "说明书附图", f"附图后出现非“图N”文本：{paragraph['text'].strip()[:40]}。")
        if len(text_paragraphs) != len(images):
            report.error("G35", "说明书附图", f"附图数量{len(images)}与图注数量{len(text_paragraphs)}不符。")
        if expected_drawings is not None and len(images) != expected_drawings:
            report.error("G35", "说明书附图", f"说明书附图图片数量{len(images)}与 JSON drawings 数量{expected_drawings}不符。")

    for title in PART_TITLES[1:]:
        index = part_indices.get(title)
        if index is not None and not paragraphs[index]["page_break"]:
            report.error("G36", title, "该部分标题缺少分页（pageBreakBefore）。")

    if core_xml:
        title = core_title(core_xml)
        if content:
            invention_name = str(content.get("invention_name") or "").strip()
            if invention_name and title != invention_name:
                report.warn("G40", "docProps/core.xml",
                            f"dc:title 为“{title or ''}”，与 invention_name“{invention_name}”不一致。")
            source_title = str(content.get("source_title") or "").strip()
            if source_title and source_title in core_xml:
                report.warn("G40", "docProps/core.xml", "core.xml 中出现 source_title，可能泄露论文信息。")
        if "source_title" in core_xml:
            report.warn("G40", "docProps/core.xml", "core.xml 中出现 source_title 字段，可能泄露论文信息。")
        if ABS_PATH_RE.search(core_xml):
            report.warn("G40", "docProps/core.xml", "core.xml 中出现绝对路径。")
    return full_text, True


def check_notes(path: Path, report: Report) -> None:
    paragraphs, full_text, _, error = load_docx(path)
    if error or paragraphs is None:
        report.warn("G37", "撰写说明", f"指定了 --notes，但文件缺失或不可读：{error or '未知错误'}。")
        return
    for phrase in NOTES_SECTIONS:
        if phrase not in full_text:
            report.warn("G38", "撰写说明", f"撰写说明缺少“{phrase}”章节。")


def check_pdf_and_previews(args: argparse.Namespace, report: Report) -> None:
    if args.require_pdf and not args.pdf:
        report.warn("G39", "PDF", "指定了 --require-pdf，但未提供 --pdf 路径。")
    if args.pdf:
        if not args.pdf.exists() or args.pdf.is_dir() or args.pdf.stat().st_size == 0:
            report.warn("G39", "PDF", f"PDF 缺失或为空：{args.pdf}。")
    if args.previews:
        if not args.previews.exists():
            report.warn("G39", "预览", f"预览目录/文件缺失：{args.previews}。")
        elif args.previews.is_dir() and not any(args.previews.iterdir()):
            report.warn("G39", "预览", f"预览目录为空：{args.previews}。")
        elif not args.previews.is_dir():
            report.warn("G39", "预览", f"--previews 应为预览图片目录：{args.previews}。")


def build_report(args: argparse.Namespace, content: dict[str, Any] | None) -> Report:
    report = Report()
    check_application_docx(args.docx, content, report)
    if args.notes:
        check_notes(args.notes, report)
    check_pdf_and_previews(args, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the generated application DOCX and related deliverables.")
    parser.add_argument("--content-json", type=Path, help="Patent content JSON used to generate the files.")
    parser.add_argument("--docx", type=Path, required=True, help="Application DOCX to verify.")
    parser.add_argument("--notes", type=Path, help="Drafting-notes DOCX to verify.")
    parser.add_argument("--pdf", type=Path, help="Exported PDF.")
    parser.add_argument("--previews", type=Path, help="Directory of page preview images.")
    parser.add_argument("--require-pdf", action="store_true", help="Warn when no PDF is available.")
    parser.add_argument("--json-out", type=Path, help="Also write the report as JSON.")
    args = parser.parse_args()

    content: dict[str, Any] | None = None
    if args.content_json:
        try:
            content = read_json(args.content_json)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: cannot read {args.content_json}: {exc}", file=sys.stderr)
            return 2

    report = build_report(args, content)
    print(format_report(report))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps({"errors": report.errors, "warnings": report.warnings,
                                             "items": report.items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
