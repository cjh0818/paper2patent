# Output Schema

The contract for `invention_brief.json` / `invention_brief.md`, the freeze record and the handoff to `paper2patent`. The JSON is the structured source of truth; the Markdown must be isomorphic (same facts, human-readable).

## Output directory

```text
<workdir>/invention_briefs/<slug>/
├── invention_brief.md
├── invention_brief.json
├── search_log.md
└── decision_log.md
```

Default: `./invention_briefs/<slug>/`. Use a lowercase hyphen-case slug. These files are local user material: do **not** commit them. If the repository tracks the output directory, add it to `.git/info/exclude` or work outside the repository; do not change `.gitignore` for this purpose. The repository ships only the sanitized synthetic example under `assets/`.

## Top-level JSON

```json
{
  "schema_version": "1.0",
  "source_type": "invention_brief",
  "slug": "low-light-image-enhancement",
  "title": "低照度图像增强方法、装置、电子设备及存储介质",
  "language": "zh-CN",
  "status": "proposal_only | frozen_for_drafting",
  "version": 1,
  "frozen_at": "2026-12-01",
  "sha256": "64位小写十六进制，或 null",
  "supersedes": null,
  "checkpoints": {
    "cp1": {"confirmed": true, "confirmed_at": "2026-11-08", "summary": "…"},
    "cp2": {"confirmed": true, "confirmed_at": "2026-11-15", "summary": "…"},
    "cp3": {"confirmed": true, "confirmed_at": "2026-11-22", "summary": "…"},
    "cp4": {"confirmed": true, "confirmed_at": "2026-12-01", "summary": "…"}
  },
  "sections": {
    "1_direction_and_problem": {},
    "2_search_scope_and_candidates": {},
    "3_baseline_and_limitations": {},
    "4_candidate_designs": {},
    "5_selected_design_and_modules": {},
    "6_evidence": {},
    "7_new_combination_and_hypotheses": {},
    "8_feasibility_dependencies_and_validation": {},
    "9_prior_art_and_inventiveness_risk": {},
    "10_contributions_and_confirmations": {},
    "11_open_items_and_next_steps": {}
  }
}
```

`supersedes` is `null` for a first version, or `{"version": <previous version>, "sha256": "<previous hash>"}` for a revision. `version` starts at 1 and increases on any change after freezing.

### Status and freeze

- `proposal_only`: an early, unfrozen brief. `frozen_at` and `sha256` must be `null`; CP4 must not be confirmed; `user_substantive_contribution.present` must be `false`. It cannot be handed to `paper2patent`.
- `frozen_for_drafting`: all of CP1–CP4 confirmed; `frozen_at` a valid date; `sha256` the SHA-256 of the exact Markdown bytes; substantive user contribution present and confirmed; at least one human inventor; applicant, ownership and self-disclosure status confirmed.

The Markdown must be UTF-8 **without BOM**, with **LF** line endings. `sha256` is computed over the exact bytes of `invention_brief.md` (do not embed the hash in the Markdown, and do not reformat the file after computing it). Any edit after freezing requires a new `version`, a new hash and a new CP4 confirmation.

The validator CLI:

```bash
python <skill>/scripts/validate_invention_brief.py BRIEF.json \
    [--md BRIEF.md] [--json REPORT.json]
```

Exit codes: 0 = valid (warnings allowed), 1 = validation errors, 2 = unreadable input. If `--md` is omitted, a sibling `<same-stem>.md` is checked when present.

## Sections

### 1. `1_direction_and_problem`

```json
{"direction": "…", "problem": "…", "application_scene": "…", "notes": "…"}
```

`direction` and `problem` are required. Keep the technical field, the problem and the scene concrete.

### 2. `2_search_scope_and_candidates`

```json
{
  "venues": ["CVPR", "ICCV", "ECCV", "NeurIPS", "ICLR", "ICML", "TPAMI", "IJCV", "TIP"],
  "year_windows": {"direction": "近3年", "baseline": "近5–10年"},
  "queries": [
    {"query": "…", "source": "web|arxiv|local_cvpr_index", "date": "YYYY-MM-DD",
     "url": "…", "hits": 12, "screened": 3, "included": 1, "excluded": 2}
  ],
  "screened_abstracts": 24,
  "full_texts_read": 5,
  "baseline_id": "P1",
  "candidate_pool": [
    {"id": "P1", "title": "…", "citation": "…", "year": 2023, "venue": "…",
     "url": "…", "public_status": "public", "decision": "included", "reason": "…"}
  ]
}
```

Frozen minimums: `screened_abstracts >= 20`, `full_texts_read >= 4`, a baseline ID, and 1 baseline. A query entry records the confirmed CP1 query; do not edit it after confirmation without recording the change.

### 3. `3_baseline_and_limitations`

```json
{
  "baseline": {
    "id": "P1", "title": "…", "citation": "…", "venue": "…", "year": 2023, "url": "…",
    "public_status": {"status": "public", "events": [
      {"type": "conference", "date": "2023-06-01", "url": "…", "note": "…"}
    ]}
  },
  "limitations": [
    {"id": "L1", "description": "…", "evidence_ids": ["E1"], "why_it_matters": "…"}
  ]
}
```

At least one limitation for a frozen brief. Every limitation that a candidate uses must have an ID. A baseline is required.

Public status is one of `not_public`, `under_review`, `public`, `unknown`; `public` requires at least one event with a date.

### 4. `4_candidate_designs`

```json
{
  "candidates": [
    {
      "id": "C1", "name": "…",
      "baseline_limitations": ["L1", "L2"],
      "mechanism": "…", "mechanism_source": "E2",
      "integration": "…",
      "non_stitching_rationale": "…",
      "provenance": "new_combination",
      "based_on": ["E1", "E2"],
      "verification": "…",
      "innovation_matrix": [
        {"dimension": "…", "baseline": "…", "candidate": "…", "prior_art": "…"}
      ],
      "feasibility": "…", "dependencies": ["…"], "effect_status": "待验证"
    }
  ]
}
```

A frozen brief has **2–3** candidates. Every candidate states the baseline limitation(s) it addresses, the borrowed mechanism and its source, the integration, and why it is not simple stitching. A candidate may be `new_combination`, `proposed` or `to_verify`; the provenance rules apply.

### 5. `5_selected_design_and_modules`

```json
{
  "selected_candidate": "C1",
  "selection_rationale": "…",
  "invention_points": [
    {"id": "IP1", "text": "…", "provenance": "new_combination", "based_on": ["E1", "E2"],
     "verification": "…", "effect_status": "预期"}
  ],
  "modules": [
    {"id": "M1", "name": "…", "function": "…", "provenance": "paper_known",
     "evidence_ids": ["E1"], "verification": "…"}
  ],
  "protection_subjects": ["方法", "装置", "电子设备", "存储介质"],
  "claim_note": "仅列保护主题，不写完整权利要求。"
}
```

- `selected_candidate` must be a candidate ID from section 4.
- `invention_points` are short technical points, not claims. `modules` describe the selected design's modules.
- `protection_subjects` lists possible subjects (方法 / 系统 / 装置 / 电子设备 / 存储介质 / 程序产品), not claim text.
- **No complete claims.** Do not put a numbered claim, "其特征在于" claim text or a full claim set in the brief. Claim layout is `paper2patent`'s responsibility.

### 6. `6_evidence`

```json
{
  "items": [
    {"id": "E1", "type": "paper", "title": "…", "citation": "…",
     "location": "§3.2", "quote": "短摘录", "url": "…", "doi": "…",
     "accessed": "YYYY-MM-DD", "public_status": "public", "provenance": "paper_known"}
  ]
}
```

IDs are unique. `paper_known` requires a citation; web sources need a URL. Quotes are short. See `reading-and-evidence.md`.

### 7. `7_new_combination_and_hypotheses`

```json
{
  "combination": "…",
  "hypotheses": [
    {"id": "H1", "statement": "…", "provenance": "new_combination",
     "based_on": ["E1", "E2"], "verification": "…", "effect_status": "待验证"}
  ]
}
```

Each hypothesis states what would be tested and how. Mark unverified hypotheses `待验证` or `预期`; never `已验证`.

### 8. `8_feasibility_dependencies_and_validation`

```json
{
  "feasibility": "…",
  "dependencies": ["…"],
  "validation_plan": [
    {"id": "V1", "item": "…", "method": "…", "effect_status": "待验证"}
  ],
  "effects": [
    {"id": "EF1", "effect": "…", "provenance": "paper_known", "evidence_ids": ["E2"],
     "effect_status": "已验证"}
  ]
}
```

Effect status is one of `已验证`, `预期`, `待验证`. `已验证` requires evidence IDs. An effect with `proposed` / `to_verify` provenance cannot be `已验证`.

### 9. `9_prior_art_and_inventiveness_risk`

```json
{
  "search": {
    "queries": ["…", "…"],
    "databases": ["Google Patents", "CNIPA"],
    "date": "YYYY-MM-DD",
    "documents": [
      {"id": "D1", "title": "…", "number": "…", "url": "…",
       "relevance": "…", "disclosure_location": "…"}
    ]
  },
  "feature_comparison": [
    {"feature": "…", "our_design": "…", "prior_art": "…", "risk": "…"}
  ],
  "motivation_obviousness": "…",
  "risk_level": "低 | 中 | 高",
  "return_to_cp3": false,
  "limitations": "检索范围与不确定性说明"
}
```

Frozen minimums: 2–3 query groups and 3–5 closest documents. A high residual risk returns to CP3; do not freeze while it is unresolved.

### 10. `10_contributions_and_confirmations`

```json
{
  "contributions": [
    {"id": "CO1", "item": "…", "source": "paper | user | agent_proposed",
     "provenance": "user_unpublished", "owner": "…", "confirmed": true,
     "confirmed_by_user": true, "evidence_ids": ["E4"]}
  ],
  "user_papers": [
    {"title": "…", "public_status": {"status": "under_review", "events": []}}
  ],
  "user_substantive_contribution": {
    "present": true, "description": "…", "confirmed": true, "confirmed_at": "YYYY-MM-DD"
  },
  "applicant": "…",
  "inventors": ["…"],
  "ownership": "…",
  "self_disclosure_status": {"status": "not_public", "events": []},
  "confirmations": {
    "substantive_contribution": true,
    "applicant_ownership": true,
    "inventors": true,
    "self_public_status": true
  }
}
```

- The user's substantive contribution is required to freeze. Without it, the brief stays `proposal_only`.
- Inventors are people, never an AI tool or model. AI assistance may be recorded as assistance, not as an inventor.
- `user_papers` records each user paper's public status (the list may be empty if none).
- `self_disclosure_status` records this design's own public events. A public baseline/user paper is prior art; under-review/not-public material is not.
- The confirmation flags record what the user confirmed at CP4.

### 11. `11_open_items_and_next_steps`

```json
{
  "open_items": [
    {"id": "O1", "item": "…", "owner": "user | agent", "status": "open | closed",
     "affects_drafting": true, "affects_sections": [8, 10]}
  ],
  "next_steps": ["…"]
}
```

Open items may remain at freeze; they must be handed over to the patent stage. `paper2patent` must list each affected open item in `gaps` or `handover` (with `source_item` set to its ID), checked by B04.

## Freeze checklist

- [ ] All 11 sections present and consistent with the Markdown.
- [ ] CP1–CP4 confirmed with dates.
- [ ] Provenance on every mechanism/module/invention point/hypothesis/effect/contribution.
- [ ] `new_combination` has ≥2 based-on rows; `paper_known` has citations; `proposed`/`to_verify` have verification; `user_unpublished` has user confirmation.
- [ ] Effects have the right status; verified effects have evidence.
- [ ] Baseline, user papers and self-disclosure status recorded.
- [ ] Substantive user contribution, human inventors, applicant/ownership and confirmations present.
- [ ] Minimum search counts met (20 abstracts, 4 full texts, 1 baseline, 2–3 candidates, 2–3 patent query groups, 3–5 documents).
- [ ] Prior-art risk not high and unresolved.
- [ ] Markdown is final UTF-8/LF without BOM; SHA-256 written to the JSON.

## Handoff to paper2patent

Use the frozen JSON and Markdown as the only source. The downstream JSON adds:

```json
{
  "source_type": "invention_brief",
  "invention_brief": {
    "slug": "…", "version": 1, "status": "frozen_for_drafting",
    "frozen_at": "YYYY-MM-DD", "sha256": "…",
    "contributions_confirmed": true
  }
}
```

`invention_brief` is a **source reference**; the `disclosure` object remains the application's publication-status record. Do not conflate them.

Mapping from brief sections:

| Brief section | Goes to the patent JSON / notes |
|---|---|
| 2 检索范围与候选 | `notes.source`, background context, `notes.prior_art` context |
| 3 基准与局限 | 背景技术 problems, `notes.risks`, baseline/limitations |
| 4 候选设计 | selection rationale and comparison in `notes`; chosen design only in the draft |
| 5 选定设计与模块 | `notes.invention_points`, `notes.claim_plan`, `notes.module_map` |
| 6 出处与证据 | `support_map` (v2, `location` starts with `交底书§`), `notes.source_categories` |
| 7 新组合与假设 | `notes.hypotheses`; unverified items cannot become paper facts |
| 8 可行性、依赖、验证 | effects and `notes.sufficiency`; unverified effects become gaps/handover |
| 9 现有技术与创造性风险 | `notes.prior_art`, `notes.risks` |
| 10 贡献归属与确认 | `disclosure`, ownership/inventor handover, `notes.handover` |
| 11 开放问题与下一步 | `gaps` / `notes.handover`; each affected open item with `source_item` |

Downstream rules:

- `source_type: invention_brief` requires `--brief <path>` and `--source <invention_brief.md>`; the checker verifies the frozen status, reference, hash and confirmation (B01/B02), the five `notes.source_categories` keys (B03), and section-11 open items in gaps/handover (B04).
- Support-map locations must start with `交底书§` (S12). Entries are labelled with provenance (S14); `proposed` / `to_verify` features must be in gaps/handover (S13).
- The patent stage must not add modules, parameters, datasets, scenarios or effects. Missing detail becomes a gap/handover item, not an invention.
- The claim layout, claim wording and claim tree remain `paper2patent`'s responsibility; invention points and protection subjects come from brief section 5.
- The application file contains no 交底书 / invention_brief / provenance / notes wording; those stay in the 撰写说明.
