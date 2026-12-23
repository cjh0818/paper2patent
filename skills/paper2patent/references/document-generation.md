# Document Generation

The JSON contract consumed by the scripts, the generation pipeline and the delivery checks. A complete, check-clean example lives in `assets/example_patent_content.json`; copy its structure. Paper mode is the default; `source_type: invention_brief` adds a frozen 技术交底书 source and its provenance (see "Invention_brief source mode").

## JSON contract

```json
{
  "invention_name": "……方法、装置、电子设备及存储介质",
  "source_title": "Paper title (drafting notes only)",
  "abstract": "≤300 characters incl. punctuation, one paragraph",
  "abstract_figure": 1,
  "claims": ["1.一种……，其特征在于，……。", "2.根据权利要求1所述的……，其特征在于，……。"],
  "description": {
    "technical_field": "本发明涉及……",
    "background": ["paragraph", "paragraph"],
    "invention_content": ["本发明的目的在于……", "为实现上述目的……", "进一步地，……", "与现有技术相比，……"],
    "drawing_description": ["为了更清楚地说明……", "图1为……；", "图2为……。"],
    "embodiments": [
      "paragraph",
      {"formula": "R(x) = I(x) / max(L(x), ε)", "label": "（1）"},
      {"table": [["方法", "指标"], ["本实施例", "23.1"]], "caption": "表1 ……"}
    ]
  },
  "drawings": [{"figure_no": 1, "title": "……的流程示意图", "type": "flowchart", "nodes": [], "edges": [], "source": "论文图2"}],
  "support_map": {
    "1": [
      {"claim": 1, "feature": "……", "location": "论文§3.1", "quote": "论文原句", "description": "说明书S102段"}
    ]
  },
  "term_glossary": [
    {"term": "规范术语", "aliases": ["……"], "claims": [1, 6], "description": "说明书S104段"}
  ],
  "disclosure": {
    "status": "not_public|public|unknown",
    "filing_date": "YYYY-MM-DD|null",
    "events": [
      {"type": "arxiv|preprint|journal|conference|proceedings|code|talk|poster|thesis|project_page|other",
       "date": "YYYY-MM-DD|null", "url": "……", "note": "……"}
    ],
    "grace_period_case": "emergency|exhibition|academic_meeting|unauthorized_leak|null"
  },
  "gaps": ["【待补充：……。】（where it appears）"],
  "notes": {
    "source": "title, authors, venue, arXiv version",
    "disclosure_status": "…",
    "risks": ["…"],
    "patentability": "…",
    "invention_points": ["区别特征：…", "技术问题：…", "技术效果：…"],
    "prior_art": "…",
    "claim_plan": ["权利要求1特征A：必要（区别特征，解决……）", "特征B：实施例选择 → 从属权利要求3", "…"],
    "unity": "多个独立权利要求之间的单一性说明（如有）",
    "module_map": [{"claim": 7, "module": "光照估计模块", "step": "S101"}],
    "sufficiency": [
      {"claim": 1, "feature": "……", "status": "disclosed", "where": "说明书S102段；论文§2.1"},
      {"claim": 2, "feature": "……检查", "status": "gap", "where": "说明书S104段", "missing": "判定准则；检查结果格式；失败阶段如何定位"}
    ],
    "worked_example": "论文附录B的完整示例（若论文没有，留空，清单会请发明人提供）",
    "handover": [
      {"category": "技术细节", "item": "各智能体所用提示词模板", "why": "充分公开"},
      {"category": "工程资料", "item": "一次真实运行的中间产物记录（输入→中间结果→输出）", "why": "具体实施方式中的完整实例"}
    ],
    "next_steps": ["…"]
  }
}
```

Field notes:

- Each description section is a string or a list. List items are paragraphs, `{"formula", "label"}` objects (centred formula line, number at the right margin; write subscripts and superscripts as `x_i`, `x_{pkg}`, `L(x)^γ`, `A^(h)` and they are typeset) or `{"table", "caption"}` objects (first row is the header; keep tables to ≤7 columns — split wider result tables — because columns are sized to their content on an A4 page).
- `claims`: one string per claim, already numbered.
- `drawings`: see `drawing-generation.md`. `drawing_assets` and `image_model_prompts` are written by the drawing script; do not write them by hand.
- `notes.sufficiency` is the result of the sufficiency audit (`patent-drafting-standard.md` §7); it is rendered as a table in the 撰写说明 and every `gap` row is added to the handover checklist. `notes.worked_example` names where the paper gives a complete worked instance; when it is empty the checklist asks the inventors for one.
- `notes.handover` is the central handover checklist (category, what to provide, why). The 撰写说明 file opens with it, merges in every `gaps` entry, and always adds the standard items (applicant/inventors and ownership, first-disclosure date and scope, prior-art search). Put requests for material that is not needed at a specific spot in the text here, rather than as inline placeholders.
- `support_map`, `gaps` and `notes` never appear in the application file; they go into the 撰写说明 document. In `support_map`, prefix the paper's own locations with 论文 ("论文§3.1", "论文图2", "论文表1") so they are not confused with the patent's 图/表 numbers.
- `support_map` still accepts the legacy string lists. The per-feature form adds `claim`, `feature`, `location`, `quote` and optional `description` (the corresponding description paragraph): the checker warns (S06–S08) when the feature is not found in the description, `location`/`quote` is missing, or the key and `entry.claim` disagree. With `check_patent_draft.py --source paper.txt`, S11 warns when a `quote` is not found in the paper text. The 撰写说明 renders a five-column table in the v2 form and the old two-column table for legacy strings.
- `term_glossary` records the chosen Chinese term, its paper aliases, the claims using it and the description location. S09 warns when the term is missing from the description; S10 warns when a listed claim uses an alias instead of the term.
- `disclosure` is the structured publication record used by the time-window checks G10–G21. The six-month window is computed **only** from the JSON `filing_date`, never from today. `status: public` requires at least one event; every event needs a valid date for the time-window checks. `grace_period_case` is only allowed when `status` is `public` (G16) and always triggers the declaration/proof reminder (G17). arXiv, code releases, talks and ordinary conferences are not one of the four 专利法第24条 cases. Legacy `notes.disclosure_status` text is still rendered after the structured section. The four fields may also sit directly at top level, or under `notes.disclosure`; the object above is preferred.
- `notes.module_map` maps each apparatus module to its apparatus claim and method step (`step`, or `feature` when a step number is not used); C28 warns about modules/steps not found or incomplete mappings. `notes.unity` explains unity when there is more than one independent claim; C29 warns when neither `claim_plan` nor `unity` is present.
- Every `【待补充：…】` placeholder in the text must also be listed in `gaps`. Word placeholders as the missing content itself ("【待补充：光照估计网络各卷积层的通道数。】"), not as "论文未给出……": the application text must not refer to the paper.
- Legacy fields still accepted: `abstract_drawing` (text containing 图N) instead of `abstract_figure`; string entries in `drawings`; string lists in `support_map`.

Write the JSON with UTF-8 and real Chinese punctuation. Prefer writing it with a file tool rather than shell heredocs, so quotes inside formulas do not break.

## Invention_brief source mode

When the source is a frozen 技术交底书, keep the paper contract and add:

```json
{
  "source_type": "invention_brief",
  "source_title": "交底书标题（仅撰写说明）",
  "invention_brief": {
    "slug": "low-light-image-enhancement",
    "version": 1,
    "status": "frozen_for_drafting",
    "frozen_at": "2026-12-01",
    "sha256": "64位小写十六进制",
    "contributions_confirmed": true
  }
}
```

Rules:

- `invention_brief` is a **source reference**; `disclosure` remains the application's own publication-status record. Never merge the two.
- Run the checker with both `--brief <invention_brief.json>` and `--source <invention_brief.md>`. The checker verifies the reference/frozen status (B01), the file/hash/version/contribution (B02), the five `notes.source_categories` keys (B03) and the section-11 open-item handoff (B04).
- `support_map` keeps the v2 form, but `location` must start with `交底书§` (S12), every entry needs `provenance` (S14), and a necessary `proposed`/`to_verify` feature must appear in `gaps` or `notes.handover` (S13). The old string map is not accepted in brief mode.
- `notes.source_categories` is required with all five keys: `paper_known`, `new_combination`, `proposed`, `user_unpublished`, `to_verify`. Values are counts or short lists; they are rendered as a notes table, never in the application.
- `notes.hypotheses` carries the brief's §7 hypotheses (and their `effect_status`); `notes.invention_points` comes from §5; `notes.handover` entries that answer this brief's open items carry `source_item` set to the brief open-item ID (for example `O1`). `gaps` may also name the ID.
- The brief's effect statuses (`已验证` / `预期` / `待验证`) must survive mapping. A `proposed`/`to_verify` item is never written as a paper fact or as a verified effect; it becomes a gap/handover item.
- Section mapping is in `input-requirements.md` and `SKILL.md`: §2–3 background/prior art, §4 selection rationale/risks, §5 invention points/claim plan/module map, §6 support map + source categories, §7 hypotheses, §8 effects/sufficiency/gaps, §9 prior art/risks, §10 disclosure/ownership/handover, §11 gaps/handover.
- The brief contains no full claims. Claim 1 and the claim tree are planned by paper2patent from §5; do not copy a claim set back into the brief.
- `generate_patent_docx.py` labels the source `交底书`, adds a `来源类别` column to the v2 support table, renders `notes.source_categories`/`notes.hypotheses`, and shows the frozen reference. The application text still contains none of these labels.
- `verify_deliverables.py` treats `交底书` and `invention_brief` in the application DOCX as G32 leakage.

## Pipeline

Run from the folder that holds the JSON; `<skill>` is this skill's directory.

```bash
# 1. Formal checks (repeat until no ERROR; judge each WARN)
python <skill>/scripts/check_patent_draft.py patent.json
#    brief mode adds the frozen source reference and verifies it:
# python <skill>/scripts/check_patent_draft.py patent.json \
#     --brief <frozen>/invention_brief.json --source <frozen>/invention_brief.md

# 2. Drawings: SVG + PNG, updates drawing_assets in the JSON
python <skill>/scripts/generate_patent_drawings.py patent.json -o out --update-json

# 3. Application DOCX + drafting notes DOCX (<name>_撰写说明.docx)
python <skill>/scripts/generate_patent_docx.py patent.json -o out/<名称>_专利申请文件.docx --require-drawings

# 4. PDF via LibreOffice + page previews
python <skill>/scripts/export_patent_pdf.py out/<名称>_专利申请文件.docx -o out/<名称>_专利申请文件.pdf --preview-dir out/preview

# 5. Accept the generated deliverables (DOCX structure, no notes leakage, figure labels)
python <skill>/scripts/verify_deliverables.py --content-json patent.json \
    --docx out/<名称>_专利申请文件.docx --notes out/<名称>_专利申请文件_撰写说明.docx \
    --pdf out/<名称>_专利申请文件.pdf --previews out/preview --require-pdf
```

The checker can optionally compare every v2 `quote` with the paper text:

```bash
python <skill>/scripts/check_patent_draft.py patent.json --source paper.txt
```

Options:

- `check_patent_draft.py --brief PATH` (brief mode only) verifies the frozen invention_brief reference; `--source` is the brief Markdown for quote/hash checks. Paper-mode `--source paper.txt` behavior is unchanged.
- `generate_patent_docx.py --number-paragraphs` prefixes description paragraphs with [0001]-style numbers (useful for review; CNIPA's filing client can also add them).
- `--embed-svg` additionally embeds the SVG (Word 2016+ then shows vector graphics; the PNG remains the fallback).
- `--notes-output PATH` / `--no-notes` control the drafting-notes file.
- `export_patent_pdf.py --content-json patent.json` renders an image-based review PDF when LibreOffice is not installed. Tell the user it is a review copy, not an editable or fileable document.
- `verify_deliverables.py` checks the five part titles and order (G31), page breaks (G36), notes/gaps leakage (G32), paper wording (G33), placeholders (G34), figure labels/counts (G35), notes and PDF/preview presence (G37–G39) and `docProps/core.xml` leakage/title (G40). G33/G34 warnings are allowed; `【待补充】` is a WARN, never a failure. Exit code 2 means an input JSON/source file was unreadable.

What the application DOCX contains: 说明书摘要 → 摘要附图 (image only) → 权利要求书 → 说明书 (name, then 技术领域, 背景技术, 发明内容, 附图说明, 具体实施方式) → 说明书附图 (each image with "图N" underneath). Each part starts on a new page; pages are numbered; A4, 宋体 小四, 1.5 line spacing.

## Delivery checks

Before telling the user the files are ready:

1. The checker reports 0 errors, and the remaining warnings are deliberate. S05 and G19 are informational (legacy `support_map` / `notes.disclosure_status`); G20 asks a complete draft for a disclosure record.
2. You have looked at every drawing PNG and at the preview pages: part order, page breaks, figures not clipped, tables intact, no placeholder you did not intend. The drawing validator's overlap warnings are advisory.
3. `verify_deliverables.py` reports 0 errors. Its G33 (“论文”/“参见图”) and G34（`【待补充】`）warnings are expected when the corresponding text is intentional.
4. Every `【待补充】` is listed in `gaps` and mentioned in your message.
5. The 撰写说明 file exists and its disclosure/risk section reflects what you found.
6. File names do not leak private paths; generated files are not committed to any repository unless the user asks.
7. In brief mode: B01–B04, S12–S14 are clean; `notes.source_categories` has all five keys; every section-11 open item and every proposed/to_verify feature is in `gaps`/`handover`; the `invention_brief` reference, `disclosure` object and brief effect statuses are not mixed.

If LibreOffice, Pillow or a Chinese font is unavailable and cannot be installed, deliver what works (the DOCX needs PNG drawings, so drawings come first) and state the limitation precisely.
