# Quality Checklist

Use before freezing and again before handoff. The validator covers the mechanical part; the rest needs judgement. Report only what the user needs (open issues, risks, what to confirm), not the checklist itself.

## A. Automated

```bash
python <skill>/scripts/validate_invention_brief.py <brief>.json \
    --md <brief>.md --json report.json
```

The validator checks metadata, 11 sections, required fields, IDs, provenance, evidence, effect statuses, confirmations, proposal/frozen consistency, freeze minimums, Markdown headings and the SHA-256 of the Markdown. Exit 0 is required. Warnings still need a reason.

## B. CP1–CP4

- [ ] Intake recorded the direction, constraints, output directory and confidentiality.
- [ ] CP1 confirmed the exact query strings before any network search; only public terms were used.
- [ ] CP2 confirmed the baseline, read pool and technical landscape.
- [ ] CP3 confirmed the selected candidate; the rejected candidates and reasons are recorded.
- [ ] After CP3, the user claimed/supplied their unpublished contribution or the brief was kept `proposal_only`.
- [ ] The lightweight patent check ran only on the selected design and the user's updated contribution.
- [ ] CP4 confirmed the final text, contribution, applicant/inventors/ownership and self-disclosure status.
- [ ] `decision_log.md` records the decisions and the CP4 confirmation.

## C. Evidence and provenance

- [ ] Every mechanism, module, invention point, hypothesis, effect and contribution has a provenance category.
- [ ] `paper_known` items have a citation/evidence ID; `new_combination` items have ≥2 based-on rows and a non-stitching rationale; `proposed`/`to_verify` items have a verification method; `user_unpublished` items have user confirmation.
- [ ] Evidence rows have an ID, location, short quote where needed, citation/URL/DOI and access date.
- [ ] No fabricated citation, DOI, date, page, number, dataset or result.
- [ ] No large copied passages; quotes are short and attributed.
- [ ] Paywalled material was not bypassed; unavailable material is recorded as a limitation/open item.
- [ ] arXiv/preprint items are labelled separately from peer-reviewed venues.
- [ ] The candidate count is 2–3, the baseline is present and the search minima are met (20 abstracts, 4 full texts, 2–3 patent query groups, 3–5 documents).

## D. Synthesis and effects

- [ ] Each candidate pairs a baseline limitation with a mechanism, states the integration and explains why it is not simple stitching.
- [ ] The innovation matrix is filled from evidence, not guesses.
- [ ] The selected candidate is one of the candidates, with a rationale.
- [ ] Effects are `已验证` / `预期` / `待验证`; verified effects have evidence; proposed/to_verify work is not claimed as verified.
- [ ] No invented experiment data; no paper result presented as the combination's result.
- [ ] No complete claims in the brief; section 5 has short invention points and protection subjects only.

## E. Contribution, ownership and disclosure

- [ ] There is a substantive user contribution, described and confirmed. If not, status is `proposal_only`.
- [ ] Applicant, inventors and ownership are confirmed; no AI is listed as an inventor.
- [ ] The baseline's public status, each user paper's public status and the design's own public status are recorded with dates.
- [ ] A public baseline/design is recognised as prior art; the grace-period limits are stated, not assumed.
- [ ] Self-disclosure events and dates are separated from the baseline's public status.

## F. Freeze and files

- [ ] The Markdown is final UTF-8/LF without BOM; no hash or JSON-only field is embedded in it.
- [ ] JSON and Markdown are isomorphic; all 11 headings are present.
- [ ] `version` is correct; `supersedes` is set for a revision.
- [ ] `frozen_at` is the CP4 date; `sha256` is the SHA-256 of the final Markdown bytes.
- [ ] Any change after freeze starts a new version with a new hash and a new CP4 confirmation.
- [ ] Output files are local (`invention_briefs/<slug>/`), not staged in git; only the sanitized example is in the repository.
- [ ] No local paths, usernames, emails, tokens or unpublished user data in the repository files.

## G. Handoff to paper2patent

- [ ] The brief is `frozen_for_drafting` with confirmed contribution; `paper2patent` receives `invention_brief.json` and `invention_brief.md`.
- [ ] The downstream JSON has `source_type: invention_brief` and the `invention_brief` reference (slug/version/status/frozen_at/sha256/contributions_confirmed).
- [ ] The downstream draft adds no modules, parameters, datasets, scenarios or effects beyond the brief.
- [ ] `support_map` locations start with `交底书§`; provenance is present; `notes.source_categories` has all five keys.
- [ ] Section-11 open items, proposed/to_verify features and missing detail are in `gaps`/`handover` with `source_item`.
- [ ] `disclosure` remains the publication-status object; `invention_brief` remains the source reference.
- [ ] The delivery message states that this is a technical disclosure prepared with AI assistance, not a legal opinion, and that a patent attorney must run a formal search and review patentability.
