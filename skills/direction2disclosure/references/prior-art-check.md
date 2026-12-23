# Lightweight Prior-Art Check

This is a scoped, lightweight check of the **selected** candidate before freezing. It is not a legal opinion, not a freedom-to-operate analysis and not a substitute for a formal search by a patent attorney. It looks for the closest patent documents and asks whether the selected features are already disclosed or obvious to combine.

## When to run it

Run it only after:

1. the user selected a candidate at CP3;
2. the agent listed the blanks/unverified points and the user claimed or supplied their own contribution;
3. the selected design and user contribution were updated.

Never run it on an unselected idea or an unpublished contribution. Use public terms only; the query privacy rules in `search-protocol.md` apply here too.

## Query groups and scope

Use **2–3 query groups**, for example:

1. the technical problem + the mechanism (`low-light image enhancement exposure-aware denoising`);
2. the feature combination (`low-light image enhancement noise variance local exposure`);
3. the application / subject matter if relevant (`low-light image enhancement method apparatus`).

Search Google Patents and CNIPA (or their public search interfaces), and include non-patent literature where useful. Record:

- query strings, database, date, URL and search result count;
- screening decisions for the closest documents;
- why each retained document is close (feature overlap, same problem, same mechanism);
- limitations of the search (language, date, access, missing result).

Privacy: do not put an unpublished module name, internal project name, company name or result number in the query. Search the public mechanism.

## Document selection and feature comparison

Select **3–5 closest documents** for a frozen brief. For each:

- publication number / title / applicant or author / date / URL;
- the relevant disclosure location (claim, paragraph, figure);
- the features it discloses;
- the features of the selected candidate it does **not** disclose.

Build a feature-level comparison:

```text
特征 | 本设计 | 对比文件D1 | 对比文件D2 | 风险
```

Distinguish:

- **Disclosed**: the feature is present in one document;
- **Suggested/obvious**: the feature is absent, but a motivation to combine exists in the document or in common technical knowledge;
- **Not found**: the feature was not found in the searched documents (not proof of novelty).

Then assess:

1. **Motivation to combine** — would a skilled person have a reason to combine the closest document(s) with the other mechanism? Cite the document's own suggestion, the shared problem, or the technical expectation.
2. **Obviousness risk** — the more predictable the combination and the fewer unexpected effects, the higher the risk.
3. **Risk level** — `低` / `中` / `高`.

Do not give a probability of grant and do not say "this is patentable". Say what the search found and what remains uncertain.

## High-risk return to CP3

If the risk is high:

1. do **not** proceed to CP4;
2. list the closest documents and the specific features that create the risk;
3. go back to CP3, revise the candidate (new combination, more specific technical adaptation, different mechanism, or narrower selection);
4. re-run the lightweight check on the revised candidate;
5. record the loop in `decision_log.md`.

A frozen brief should carry at most a `中` or `低` residual risk, with the remaining uncertainty written down. A high residual risk that has not been redesigned is a reason not to freeze.

## What goes in section 9

```json
{
  "search": {
    "queries": ["…", "…"],
    "databases": ["Google Patents", "CNIPA"],
    "date": "YYYY-MM-DD",
    "documents": [
      {"id": "D1", "title": "…", "number": "…", "url": "…", "relevance": "…", "disclosure_location": "…"}
    ]
  },
  "feature_comparison": [
    {"feature": "…", "our_design": "…", "prior_art": "…", "risk": "…"}
  ],
  "motivation_obviousness": "…",
  "risk_level": "低|中|高",
  "return_to_cp3": false,
  "limitations": "…"
}
```

The validator enforces 2–3 query groups and 3–5 documents for a frozen brief. A search with fewer documents is incomplete, not a clean result.

## Legal disclaimer

Record in the brief and say in the delivery message:

- this is a lightweight technical search, not a legal opinion;
- the search is limited by the databases, languages, date and query terms used;
- a patent attorney must run a formal prior-art/novelty/inventiveness search and review the claims before filing;
- no statement about grant, validity or infringement is made.
