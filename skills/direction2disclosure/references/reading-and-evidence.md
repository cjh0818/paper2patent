# Reading and Evidence

How to read the pool and record what each row actually supports. Evidence is the backbone of the brief: a candidate, limitation, invention point or effect without a traceable row is an assertion, not a finding.

## Evidence row fields

Every row in `sections.6_evidence.items` has:

| Field | Meaning |
|---|---|
| `id` | Stable ID used by other sections (`E1`, `E2`, …); unique |
| `type` | `paper`, `patent`, `web`, `code` or `other` |
| `title` | Source title |
| `citation` | Authors/venue/year for a paper or patent number; what makes the source findable |
| `location` | Section, page, figure, table, equation or paragraph |
| `quote` | Short verbatim excerpt from the source, if needed |
| `url` / `doi` | Link or DOI; `url` is required for web sources |
| `accessed` | Date read, `YYYY-MM-DD` |
| `public_status` | `public`, `not_public`, `under_review` or `unknown` |
| `provenance` | `paper_known`, `new_combination`, `proposed`, `user_unpublished` or `to_verify` |

Use the same ID everywhere it is cited. A row that only says "the literature" is not evidence.

## Short quotes and citations

- A quote is a **short** excerpt (well under 240 characters) that carries the specific claim; the citation and location do the rest.
- Do not paste whole paragraphs, equations, tables or a paper's abstract into the brief. Rewrite the technical content in your own words and keep only the phrase that needs exact wording.
- Report the source's strength: "reports 2.1 dB on a synthetic split" is not "improves performance by 2.1 dB in all settings".
- Quote the version you read. If a source has several versions, record the version/date.
- A paraphrase still needs a row and a location; a claim with no location is not evidence.

## Paywalled and unavailable material

- Do not bypass a paywall, login wall, or access restriction, and do not copy paywalled text into the brief.
- Ask the user to supply the paper, a legal copy, or the relevant section. Record `public_status` and the limitation.
- A paper you could only see as an abstract stays an abstract-level lead; do not attribute mechanisms, numbers or limitations to it.
- If a key paper cannot be obtained, record the gap in section 11 and section 8's validation plan; do not fill the mechanism from memory.

## Reading a full text

Read the section that defines the mechanism, not only the abstract. For each included paper, capture:

1. the problem and the baseline it compares with;
2. the mechanism (inputs, operations, outputs) and the exact location;
3. the experimental setting and what the reported numbers compare;
4. limitations the paper itself states or that the user needs to know;
5. the public status and dates.

Separate the paper's own contribution from prior art it cites, and from your proposed integration. Do not attribute your combination to the paper.

## Public-status recording

Record public status for:

- **the baseline** (section 3 `public_status`);
- **each user-supplied paper** (section 10 `user_papers`);
- **this design itself** (section 10 `self_disclosure_status`);
- optionally each evidence row and candidate-pool item.

Statuses:

- `not_public` — no public disclosure found;
- `under_review` — submitted or in confidential review, not publicly available;
- `public` — published, posted, presented, code released, or otherwise publicly available; list events with dates;
- `unknown` — not checked or cannot be determined; say so rather than assuming.

A public paper, patent, arXiv post, code release, talk or project page is prior art against the design. Under-review and not-public material is not, but the user must not disclose it to a search engine or a public query. The design's own public status is a separate record from the baseline's; do not merge them.

## Provenance semantics

Every mechanism, module, invention point, hypothesis, effect and contribution is labelled:

| Category | Meaning | Required support |
|---|---|---|
| `paper_known` | Directly described in a cited paper or patent | At least one evidence citation (`evidence_ids`) |
| `new_combination` | A combination or adaptation of known mechanisms | At least two based-on rows (`based_on`; each a cited source/evidence row), plus a rationale why it is not simple stitching |
| `proposed` | Agent-proposed integration or design choice not yet shown to work | A verification method (`verification`) |
| `user_unpublished` | The user's unpublished contribution or material | User confirmation (`confirmed_by_user: true`) and a description |
| `to_verify` | A hypothesis or dependency that must be tested | A verification method (`verification`) |

Rules:

- A mechanism with no provenance cannot be frozen. If the origin is unknown, use `to_verify` and give a verification method.
- `paper_known` does not mean "generally known"; it means the cited row supports this specific statement.
- `new_combination` is a claim about the combination, not a licence to invent the components. Each component still needs its own support.
- `proposed` / `to_verify` must not appear in the application as established paper facts and must be handed over as gaps/open items.
- `user_unpublished` requires the user to confirm the contribution; an agent must not mark the user's idea as their own contribution.
- Effects use a separate status: `已验证`, `预期` or `待验证`. A `已验证` effect needs evidence; `proposed`/`to_verify` work cannot be marked `已验证`.
