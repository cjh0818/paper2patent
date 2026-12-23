# Claude Code Instructions

This repository publishes Paper2Patent prompt templates and AI agent skills for converting academic papers into Chinese invention patent application drafts.

## Project Skills

- Use `.claude/skills/paper2patent/SKILL.md` when the task involves paper-to-patent conversion, claim drafting, patent specification drafting, patent drawing descriptions, fidelity checks against a source paper, or turning a frozen `invention_brief` (技术交底书) into a patent application draft (`source_type: invention_brief`).
- Use `.claude/skills/direction2disclosure/SKILL.md` when the task involves turning a research direction, seed paper or unpublished idea into a 技术交底书: CP1–CP4 confirmation, literature discovery, evidence/provenance, candidate synthesis, lightweight prior-art check and freeze. This skill creates the brief; paper2patent consumes only a frozen brief. It is not legal advice and does not promise patentability.

## Repository Rules

- Keep generated patent drafts, unpublished papers, invention disclosures, and private user materials out of git.
- Do not add local machine paths, usernames, API keys, tokens, cookies, phone numbers, emails, addresses, or identity numbers to `skills/` or `.claude/skills/`.
- Keep skill instructions concise; move long drafting rules into `references/`.
- Preserve UTF-8 Markdown and the existing Chinese patent terminology.
- Keep `invention_briefs/` outputs, search logs, decision logs and generated PDFs local. Only the sanitized synthetic examples in `assets/` belong in git. Do not add a `.gitignore` rule for this; use `.git/info/exclude` or an external work directory.
- Never write private paths, emails, tokens or unpublished material into `skills/` or `.claude/skills/`.
- `paper2patent` brief mode must not add modules, parameters, datasets or effects beyond the frozen brief; `proposal_only` and unconfirmed contributions are refused; AI is never an inventor.

## Validation

Run skill validation after changes:

```powershell
$env:PYTHONUTF8='1'; python <skill-creator>/scripts/quick_validate.py skills/paper2patent
$env:PYTHONUTF8='1'; python <skill-creator>/scripts/quick_validate.py .claude/skills/paper2patent
$env:PYTHONUTF8='1'; python <skill-creator>/scripts/quick_validate.py skills/direction2disclosure
$env:PYTHONUTF8='1'; python <skill-creator>/scripts/quick_validate.py .claude/skills/direction2disclosure
git diff --check
```

Validate the invention brief example:

```bash
python3 skills/direction2disclosure/scripts/validate_invention_brief.py \
    skills/direction2disclosure/assets/example_invention_brief.json \
    --md skills/direction2disclosure/assets/example_invention_brief.md
```

Use the repository test harness (local, not tracked): `python3 -m unittest discover -s tests -t .` and `python3 tests/validate_skill.py`.

Smoke-test the scripts on the bundled example (outputs go to a temporary folder outside git):

```bash
mkdir -p /tmp/p2p && cp skills/paper2patent/assets/example_patent_content.json /tmp/p2p/example.json
python skills/paper2patent/scripts/check_patent_draft.py /tmp/p2p/example.json
python skills/paper2patent/scripts/generate_patent_drawings.py /tmp/p2p/example.json -o /tmp/p2p/out --update-json
python skills/paper2patent/scripts/generate_patent_docx.py /tmp/p2p/example.json -o /tmp/p2p/out/example.docx --require-drawings
python skills/paper2patent/scripts/export_patent_pdf.py /tmp/p2p/out/example.docx -o /tmp/p2p/out/example.pdf --preview-dir /tmp/p2p/out/preview
```

Brief-mode fixtures are local; when testing, pass both flags:

```bash
python3 skills/paper2patent/scripts/check_patent_draft.py <patent_with_brief>.json \
    --brief <frozen>/invention_brief.json --source <frozen>/invention_brief.md
```

Keep `skills/paper2patent/` and `.claude/skills/paper2patent/` identical, and keep `skills/direction2disclosure/` and `.claude/skills/direction2disclosure/` identical (`diff -r`, after removing `__pycache__`). A change to either skill must be mirrored.

To judge whether a change improves draft quality, follow `evals/README.md` (fixed conditions, several papers and runs, blind pairwise review with `evals/rubric.md`). Never commit files under `evals/inputs/` or `evals/runs/`.
