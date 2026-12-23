# Disclosure Status, Contribution and Ownership

Public status decides whether the design and its sources are prior art. Contribution and ownership decide whether the brief can be frozen and who is responsible for it. These are hard gates, not paperwork.

## Public statuses

For the baseline, each user paper, each evidence row (optional) and the design itself, record one of:

| Status | Meaning | Effect on the disclosure |
|---|---|---|
| `not_public` | No public disclosure found | The content is not prior art; keep it out of public queries |
| `under_review` | Submitted or in confidential review, not publicly available | Not public; do not send the content to a search engine |
| `public` | Published, posted (arXiv/preprint), presented, code released, project page, thesis available | Prior art from the date of first public availability; list events and dates |
| `unknown` | Not checked or cannot be determined | Say so; do not assume it is safe |

A `public` status needs at least one event:

```json
{"type": "arxiv|preprint|journal|conference|proceedings|code|talk|poster|thesis|project_page|other",
 "date": "YYYY-MM-DD", "url": "…", "note": "…"}
```

Record the **earliest** public date and each later event. A conference talk, poster or code release can be public even when the paper is not yet published.

### The three records are separate

1. **Baseline paper** — section 3 `baseline.public_status`. It is prior art if public.
2. **User's own papers** — section 10 `user_papers`. Each has its own public status.
3. **This design** — section 10 `self_disclosure_status`. This is the application's own prior disclosure; it decides the novelty/grace-period problem, not the prior-art status of the baseline.

Do not merge them, and do not use the design's self-disclosure status as the baseline's status. The patent stage's `disclosure` object records the application's own publication status; the brief's `invention_brief` object remains a source reference. In `paper2patent`, keep both.

### Self-disclosure consequences

- A public baseline/user paper is prior art against the application, whatever the design's own status.
- If this design has been posted, published, presented or released, it is prior art against itself from that date. The six-month grace period under 专利法第24条 covers only four narrow cases; arXiv, ordinary conferences, code and talks do not qualify. Do not assume a venue qualifies. A patent attorney must confirm.
- If the design is `not_public`, the user should file before any public disclosure.
- If `unknown`, do not tell the user it is safe; list the check and record the uncertainty.

## Contribution

At CP3, after the candidate is selected, list the blanks and unverified points. Ask the user, item by item, to:

- claim a contribution the user already made (a new module, an unpublished dataset, an adaptation, a failure analysis);
- confirm or correct a proposed integration;
- supply missing technical detail, or mark it as unknown.

Record each contribution in section 10 with its source:

- `paper` — from a cited paper;
- `user` — the user's own contribution (normally `user_unpublished`);
- `agent_proposed` — proposed by the agent (normally `proposed` or `to_verify`).

A proposed integration is not a user contribution. The agent must not relabel its proposal as the user's idea, and must not add a user contribution the user did not confirm.

**Substantive user contribution** means the user supplied or confirmed a technical contribution beyond selecting among public papers: an unpublished mechanism, data/label process, adaptation, implementation detail or a non-obvious design decision. If there is none, the brief is `proposal_only`. Do not freeze it and do not hand it to `paper2patent`.

## Ownership, applicant and inventors

At CP4, confirm:

- the applicant (person or organisation) and the basis for ownership (for example, work done in a unit may be a 职务发明, so the unit is normally the applicant);
- every inventor, with their contribution; inventors must be natural persons;
- that no AI tool, model or assistant is listed as an inventor — AI can assist with drafting and analysis but cannot be an inventor;
- that the contribution/ownership table is accurate and the user is authorised to include the material.

The brief or downstream draft must not invent an applicant, inventor, ownership or contribution. If the user has not confirmed, the brief cannot be frozen.

## Confidentiality

- Do not put an unpublished module name, internal project name, company name, result or personal data into a public search query.
- Do not copy unpublished user material into a public repository; keep the brief local.
- Record a short AI-assistance note: tools may help search, summarise and draft; the user confirms the technical content, contribution and inventorship. This is not a legal determination.

## Handoff items for the patent stage

Record in section 10 / section 11 and pass to `paper2patent`:

- the frozen brief's version and SHA-256;
- the applicant, inventors and ownership confirmation;
- the self-disclosure events and dates (and the baseline's public status separately);
- any still-open contribution or ownership question;
- the user's contribution description and what remains proposed/to_verify.

The patent stage must surface these in the 撰写说明 handover list, never in the application text.
