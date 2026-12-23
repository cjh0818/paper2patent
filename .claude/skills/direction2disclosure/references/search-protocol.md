# Search Protocol

How to scope, confirm, run and record the literature search for a direction. The default scope is a starting point, not a fixed rule; the user's CP1 confirmation overrides it.

## Default scope

| Item | Default |
|---|---|
| Conferences | CVPR, ICCV, ECCV, NeurIPS, ICLR, ICML |
| Journals | TPAMI, IJCV, TIP |
| Direction / related work | last 3 years |
| Baseline / existing technology | last 5–10 years |
| Language | English papers first; Chinese patent literature for the prior-art check |
| arXiv | included, but labelled separately from peer-reviewed venues |
| Scale | screen 20–30 abstracts, read 4–8 full texts, choose 1 baseline and 2–3 candidates |
| Output | `<workdir>/invention_briefs/<slug>/` |

If the direction is a new scene with little literature, widen the years or venues and record why. If it is crowded, keep the default and say which closest work is still missing.

## Optional local CVPR index

A repository may contain `cvpr-README.md` as an offline CVPR discovery aid. It is **not** packaged with this skill. Use it only when the user points to it or it exists in the current workspace; treat its entries as candidate leads and verify them. If it is absent, fall back to web search without comment. Never cite the index file itself as evidence.

## Our own paper search (CP1)

Before any network call, present a short search plan:

```text
检索范围：CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML + TPAMI/IJCV/TIP
年份：方向近3年；基准/现有技术近5–10年
数量：摘要20–30篇；全文4–8篇；基准1篇；候选2–3个
检索式：
1) ……
2) ……
3) ……
是否确认按以上范围检索？
```

The user must confirm the **exact query strings** (CP1). Record `checkpoints.cp1` with the confirmed queries. If the user changes a query, record the new one.

### Query privacy

Only send public, generic technical terms. Before sending, remove:

- unpublished module, method or dataset names;
- internal project names, company names, product names and customer names;
- result numbers, target performance claims, experiment settings not yet public;
- names of inventors, authors of unpublished work, or other personal data;
- anything the user marked confidential or under review.

For an unpublished idea, search the general mechanism ("exposure-aware low-light denoising"), not the proposed system name. If a query would reveal a confidential detail, replace it with a generic term or do not run it; record the decision.

## Running the search

1. Search each confirmed query on the general web (and arXiv where useful).
2. Keep a screening table: query, URL, date, title, venue/year, abstract decision, full-text decision, reason.
3. Read the abstract first. Include a paper for full-text reading only when it defines a mechanism, baseline or evaluation the direction needs.
4. Label every arXiv / preprint item separately from peer-reviewed items.
5. Prefer primary papers and official venue pages. Do not treat a search snippet as evidence for a mechanism; open the source.
6. When a paper is behind a paywall, do not bypass it. Ask the user for an accessible copy and record the limitation.

A search_log.md entry should contain at least:

```text
日期：YYYY-MM-DD
查询式：……
来源：web / arXiv / local CVPR index
URL：……
命中：……
筛选：摘要纳入/排除 + 理由；全文纳入/排除 + 理由
公开状态：public / not_public / under_review / unknown（论文）或本设计自身状态
```

## Screening counts

The frozen minimums are **20 abstracts screened**, **4 full texts read**, **1 baseline**, **2–3 candidate designs**, **2–3 patent query groups** and **3–5 closest patent documents**. These are minimums for a frozen brief, not a target for padding:

- Do not count a search snippet or an abstract as a full-text read.
- Do not count the same paper twice under different venues.
- Count a paper excluded at full text as read, and record why.
- If the user supplies a baseline or a full text, record that it came from the user.
- If the direction genuinely lacks enough literature, record the shortfall and ask the user before freezing; a brief below the minimum cannot be frozen.

## Baseline selection

Choose the closest existing method the direction improves on, normally the strongest baseline in the read pool or the method the candidate builds on. Record:

- title, authors/venue/year, citation, URL/DOI;
- why it is the baseline;
- which limitations the synthesis uses;
- its public status and dates (section 3).

The baseline may be the user's own paper or a benchmark the user names at intake. Record that fact in `checkpoints` and section 3; a user paper's public status is still required.

## arXiv and preprints

- Label `arxiv` or `preprint` explicitly in the candidate pool and evidence rows.
- Use the version and date you actually read; note that later versions may differ.
- An arXiv paper is public from posting, so it is prior art against the design. Do not present it as unpublished.
- A double-blind submission under confidential review is not public; record it as under review only if the user says so, and do not cite confidential reviews as evidence.

## What not to do

- Do not invent a citation, DOI, venue, year, result or page number.
- Do not copy a search result's paragraph into the brief; use a short quote plus citation.
- Do not silently broaden a query after CP1 confirmation.
- Do not include the user's unpublished contribution in a public query.
- Do not treat the search as a formal patentability or freedom-to-operate opinion.
