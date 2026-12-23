# Synthesis

Turn the baseline and the read pool into 2–3 candidate designs. The goal is a small, comparable set of technically specific options, not a list of vague ideas.

## Pair limitations with mechanisms

Start from the baseline's limitations. For each limitation (section 3):

1. Name the limitation precisely: what fails, under which condition, and why (with evidence).
2. Find a mechanism in a different paper that addresses that limitation or supplies the missing capability.
3. State the integration: what is added, replaced, trained or constrained, and at which step/module.
4. State why the result is **not a simple stitch-together**: shared representation, joint objective, ordering constraint, a new dependency, or an adaptation that changes how the parts interact. If you cannot state a reason, it is likely stitching; say so and reconsider.
5. Mark provenance for each part. The integration layer is normally `new_combination`; a new untested choice is `proposed` or `to_verify`.

Pairing table (use this shape in the candidate):

| Candidate | Baseline limitation | Borrowed mechanism | Source row | Integration | Not-simple-stitching rationale |
|---|---|---|---|---|---|
| C1 | L1, L2 | … | E2 | … | … |

## Candidate fields

Each candidate in `sections.4_candidate_designs.candidates` needs:

- `id` (`C1`, `C2`, `C3`), `name`;
- `baseline_limitations` (list of limitation IDs);
- `mechanism` and `mechanism_source` (or evidence IDs);
- `integration`;
- `non_stitching_rationale`;
- `provenance` and its required support (`based_on`, `verification`, or user confirmation);
- `innovation_matrix` — dimensions to compare (for example: representation, supervision, compute, failure mode);
- `feasibility`, `dependencies`;
- `verification` / `effect_status`.

Give **2–3** candidates for a frozen brief. A candidate that is just the baseline with a known module swapped in needs an explicit reason why the adaptation is technical, or it should be dropped.

## Innovation matrix

For each candidate, compare at least the baseline, the candidate and the closest prior art. The matrix is not a scorecard; it is a concise way to see what is new. Suggested dimensions:

- technical problem / failure mode addressed;
- representation or data used;
- supervision, training signal or constraint;
- integration point in the pipeline;
- compute / deployment constraint;
- known prior art and the feature difference.

Every row should be traceable to evidence or labelled proposed/to_verify. Do not fill a cell with a guess.

## Non-stitching rationale

A combination is more than stitching when at least one of these is true and supported:

- the mechanisms share a representation or a jointly trained objective;
- one mechanism supplies a constraint or signal the other consumes;
- the order is necessary (for example, an estimate must precede a gain decision);
- the adaptation changes the behavior of a component, not just adds a parallel branch;
- the combination removes a failure mode the components exhibit separately.

"Both are useful" and "they are complementary" are not rationales. If the only rationale is that the components are well known, mark the candidate `to_verify` and propose a discriminating experiment.

## Proposed and to_verify

An integration/adaptation layer may be proposed by the agent. It must be labelled `proposed` or `to_verify` and carry a **verification method**: what would be measured, on what data/setting, against which baseline. Never fabricate the result. If a proposed mechanism is needed for the claims, it becomes a gap/open item and a handover item for the patent stage; it cannot be presented as a paper fact.

## Effects

Each effect (section 8, and any effect in section 7) is marked:

- `已验证` — supported by a cited experiment, with the setting and comparison stated;
- `预期` — expected from a cited mechanism or theory but not tested for this design;
- `待验证` — a hypothesis to test.

A verified effect requires evidence IDs. A `proposed`/`to_verify` item cannot be `已验证`. Do not turn a component paper's result into the combination's result. Report numbers only as the source reports them, with the dataset, metric and comparison.

## Selection input for CP3

Present the candidates with: the limitation each addresses, the mechanism, the non-stitching reason, the main risk, the validation cost and a recommendation. Let the user select at CP3. Record the rejected candidates and the reason in `decision_log.md`; after selection, ask the user to claim or supply their unpublished contribution before the patent check and CP4.
