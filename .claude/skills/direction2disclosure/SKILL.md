---
name: direction2disclosure
description: Turn a research direction, seed paper or unpublished idea into a Chinese invention disclosure (技术交底书) through four confirmed checkpoints (CP1 search scope, CP2 baseline and candidate pool, CP3 design selection, CP4 freeze). Covers literature discovery, evidence and provenance labels, candidate synthesis, a lightweight prior-art check, contribution and ownership confirmation, and a frozen Markdown plus JSON handoff for paper2patent. Use for 方向转交底书, 技术交底书, 专利挖掘, 候选方案比较 or an invention_brief. Not legal advice; it does not promise patentability.
---

# Direction2Disclosure

Turn a research direction into a Chinese **技术交底书** that a patent attorney can review and that `paper2patent` can later turn into an application draft. The output is a structured, evidence-backed disclosure, not a patent application and not legal advice. It does not promise that anything is patentable.

The deliverable is a **frozen** `invention_brief.json` plus its human-readable `invention_brief.md`. Freezing records the version, the four user confirmations and a SHA-256 hash of the Markdown. `paper2patent` accepts only a frozen brief with confirmed user contribution.

## What good looks like

1. **A real direction, not a wish.** The problem, technical field, application scene and search scope are concrete enough that another researcher can reproduce the search.
2. **A baseline and limitations with evidence.** Every limitation points to a specific paper, patent, section or page; short quotes are recorded with a citation, never large copied passages.
3. **2–3 candidate designs, not one.** Each candidate pairs one baseline limitation with one mechanism taken from a cited paper, states how it is integrated, and explains why the result is not a simple stitch-together.
4. **Provenance everywhere.** Every mechanism, module, invention point, hypothesis and effect carries one of `paper_known`, `new_combination`, `proposed`, `user_unpublished` or `to_verify`. Unlabelled mechanisms are not allowed.
5. **Honest effects.** Each effect is marked `已验证`, `预期` or `待验证`; a verified effect has evidence, and an unverified effect is never written as verified.
6. **A contribution the user actually owns.** Freezing requires substantive user contribution, identified human inventors, and confirmed applicant, ownership and self-disclosure status. AI cannot be an inventor.
7. **A clean handoff.** The brief stops at a short invention-point and protection-subject list. It does not contain full claims, and no confidential query, unpublished module name, result or company detail was sent to a web search.

## Workflow

### 0. Intake

Collect, in the user's language:

- the direction or problem, and the technical field / application scene;
- optional seed papers, the user's own papers, or a baseline the user wants;
- constraints: venues, year windows, how many abstracts/full texts/candidates;
- the output work directory and confidentiality constraints;
- public status of the baseline, the user's papers, and **this design** (not public / under review / published / arXiv / code / talk, with dates).

Default search scope: CVPR, ICCV, ECCV, NeurIPS, ICLR, ICML, TPAMI, IJCV, TIP; the direction for the last 3 years and the baseline / prior art for the last 5–10 years; English papers first; arXiv included but labelled separately. Default scale: screen 20–30 abstracts, read 4–8 full texts, choose 1 baseline and 2–3 candidates. The repository's `cvpr-README.md` is only an optional local CVPR discovery aid and is not packaged with this skill; fall back to web search when it is absent.

### 1. CP1 — search scope and public query confirmation

Write the venues, year windows, expected counts and **the exact query strings** you intend to send. Confirm them with the user before any network search. Only public, generic terms may leave the machine: never include an unpublished module name, result, company name or other confidential detail. Record the confirmation in `checkpoints.cp1`. Read `references/search-protocol.md`.

### 2. Discovery

Run the confirmed searches (host web search/fetch, plus the optional local CVPR index if present). Record query, URL, date, hits, screening decision and inclusion/exclusion reason. Screen 20–30 abstracts, read 4–8 full texts, choose the baseline. If key material is behind a paywall, do not bypass it: ask the user to supply the paper or an accessible copy. Label arXiv items separately. Record the public status of the baseline and of any user paper. Read `references/reading-and-evidence.md`.

### 3. CP2 — baseline and candidate pool

Show the user the baseline, the read pool and the technical landscape. State explicitly which public-status records are still missing. Confirm before synthesis. Record in `checkpoints.cp2`.

### 4. Synthesis

For each candidate, pair one baseline limitation with one mechanism taken from a cited paper, state the integration/adaptation layer, and explain why the combination is not simple stitching. Build the innovation matrix (baseline / candidate / prior art) and assign provenance to every item. Propose 2–3 candidates, never one. Mark the integration layer `proposed` or `to_verify` with a verification method; do not invent experimental data. Read `references/synthesis.md`.

### 5. CP3 — selection and user contribution

Show the candidates, the risks and a recommendation. Let the user select. Then list the blanks and unverified points and ask the user to claim or supply their own unpublished contribution, item by item. Update the selected design and record the user's contribution and confirmation. Record `checkpoints.cp3`.

### 6. Lightweight patent / prior-art check

Only on the selected candidate, after the user's contribution is recorded. Run 2–3 query groups on Google Patents / CNIPA, screen 3–5 closest documents, compare at feature level, and state the motivation/obviousness risk. A high risk goes back to CP3 before freezing. Never send unpublished contributions to the search. This is not a legal opinion and does not replace a formal search by a patent attorney. Record the search in section 9. Read `references/prior-art-check.md`.

### 7. CP4 — freeze

Present the disclosure, contribution/ownership table, prior-art risk and open items. Confirm with the user:

- substantive user contribution;
- applicant, inventors and ownership;
- the self-disclosure status of this design and its dates;
- the final text.

Only then set `status: frozen_for_drafting`, record `frozen_at`, and compute `sha256` from the exact UTF-8 Markdown bytes (no BOM, LF). Any later change creates a new version and a new CP4 confirmation. Read `references/disclosure-status.md` and `references/output-schema.md`.

### 8. Outputs

Write to `<workdir>/invention_briefs/<slug>/` (default `./invention_briefs/<slug>/`):

- `invention_brief.md` — human-readable, isomorphic to the JSON;
- `invention_brief.json` — the structured source of truth, with the Markdown hash;
- `search_log.md` — queries, URLs, dates, screening decisions;
- `decision_log.md` — CP1–CP4 decisions, candidates rejected, user contributions.

These files are local user material: do not commit them to git. The repository ships only the sanitized synthetic example under `assets/`. Validate before handoff:

```bash
python <skill>/scripts/validate_invention_brief.py <workdir>/invention_briefs/<slug>/invention_brief.json \
    --md <workdir>/invention_briefs/<slug>/invention_brief.md --json <workdir>/report.json
```

Fix every ERROR. The validator checks metadata, all 11 sections, provenance, evidence, effects, confirmations, freeze consistency and the Markdown hash/headings. Read `references/output-schema.md` and `references/quality-checklist.md`.

## Hard gates

- **No user substantive contribution → `proposal_only`.** Do not freeze, do not mark CP4, do not hand this to `paper2patent`.
- **No invention is complete without a human inventor.** AI tools may assist; they are never named as inventors. Record the user's contribution and the applicant/ownership confirmation.
- **No unlabelled mechanism.** `paper_known` needs a citation; `new_combination` needs at least two based-on rows; `proposed` / `to_verify` need a verification method; `user_unpublished` needs user confirmation.
- **No invented results.** Never write a `待验证` effect as `已验证`. Never fabricate an experiment, number, dataset, module or citation.
- **No full claims in the brief.** Section 5 lists short invention points and possible protection subjects (方法/系统/存储介质) only. Claim layout belongs to `paper2patent`.
- **No legal promise.** State once that this is a technical disclosure prepared with AI assistance, not a legal opinion, and that a patent attorney must run a formal prior-art search and review patentability.
- **No confidential search traffic.** Public terms only; CP1 confirms the query strings; unpublished contributions stay out of web/patent search.
- **Public status is recorded for the baseline, the user's papers and this design itself.** Prior publication is prior art; under-review and not-public are not. See `references/disclosure-status.md`.

## Workspace and handoff

Keep the brief, search log, decision log and any PDF local. If the repository tracks them, add the output directory to `.git/info/exclude` or work outside the repository; do not change `.gitignore` for this purpose.

For `paper2patent`, the frozen files are the only source. Hand over the `invention_brief.json` plus `invention_brief.md`; the downstream draft must use `source_type: invention_brief`, `--brief`, `--source` and a support map whose locations start with `交底书§`. Sections 2–11 map to notes/background/prior art, module map, hypotheses, effects, gaps and handover as described in `references/output-schema.md`. The patent stage must not add modules, parameters or effects beyond the frozen brief.

## References

- `references/search-protocol.md` — venues, windows, privacy, CP1, screening and arXiv/local-index rules.
- `references/reading-and-evidence.md` — evidence rows, short quotes, paywalls, public status, provenance.
- `references/synthesis.md` — limitation/mechanism pairing, candidates, innovation matrix, effect rules.
- `references/prior-art-check.md` — lightweight patent search and high-risk return.
- `references/output-schema.md` — exact JSON/Markdown contract, output directory, freeze/hash/version and handoff.
- `references/disclosure-status.md` — public statuses, contribution, ownership, inventors and AI assistance.
- `references/quality-checklist.md` — pre-freeze and handoff checklist.

## Common requests

| Request | What to do |
|---|---|
| 帮我把这个研究方向做成技术交底书 | Full workflow, CP1–CP4 |
| 先帮我检索这个方向，看看有什么基准和候选 | Intake → CP1 → Discovery → CP2; stop for confirmation |
| 我有一篇自己的论文/一个想法，想做专利挖掘 | Record its public status; treat it as user material; build candidates from public literature |
| 比较这几个候选方案 | Synthesis with the innovation matrix; CP3; then contribution confirmation |
| 帮我查一下这个方案有没有专利 | CP3-selected design only; lightweight check; high risk returns to CP3 |
| 这是我冻结好的 invention_brief，交给 paper2patent | Verify `frozen_for_drafting`, contribution and hash, then use paper2patent's brief mode |
