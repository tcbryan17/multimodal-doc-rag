# 12. Judge calibration

## What it does
Calibration asks how far the judge can be trusted. The owner hand-grades about 30 answers without seeing the judge's verdicts, using the same evidence the judge saw (including the figure images). Then `agreement` compares the two sets of grades for correctness and faithfulness. It reports raw agreement (the share of identical grades) and Cohen's kappa, which is `(p_o - p_e) / (1 - p_e)`, where `p_e` is the agreement two raters would reach by chance given their own grade frequencies. Raw agreement flatters a judge when one grade dominates. Kappa is `None` when both raters only ever gave one grade. Each calibration entry records the judge model and a fingerprint (a SHA-256 over the model, the output cap and the rendered prompt, first 12 hex characters). `agreement` refuses a file that mixes judges, and the release check blocks if the fingerprint differs from the final run's. The gate is the worse kappa of the two dimensions, at 0.60 or more. Today kappa treats 0.5 and 1 as different labels, with no partial credit, and has no interval.

## Where it lives
- `src/multimodal_doc_rag/evals/calibration.py::cohens_kappa`
- `src/multimodal_doc_rag/evals/calibration.py::raw_agreement`
- `src/multimodal_doc_rag/evals/calibration.py::agreement`
- `src/multimodal_doc_rag/evals/calibration.py::interpret_kappa`
- `src/multimodal_doc_rag/evals/calibration.py::sample_entries`
- `src/multimodal_doc_rag/evals/judge.py::judge_fingerprint`
- `src/multimodal_doc_rag/evals/gates.py::check_calibration`
- `src/multimodal_doc_rag/evals/gates.py::calibration_problems`
- `src/multimodal_doc_rag/evals/agreement_stats.py::kappa_bootstrap_ci`
- `src/multimodal_doc_rag/evals/agreement_stats.py::weighted_kappa`

## What was chosen and why
ADR 0011 requires the judge to be measured against human grades. ADR 0016 turns that into a gate (kappa at least 0.60, on the worse dimension), because if the judge disagrees with the owner its correctness and faithfulness scores cannot be trusted. ADR 0017 sets the minimum at 25 hand grades. ADR 0019 ties calibration to one judge configuration. The fingerprint is computed, not a hand-kept version string, so it cannot drift from the code, and it changes when the system prompt or the message layout changes. A mismatch blocks release, as missing evidence does elsewhere. The cost is that any judge change, even a typo, means grading again. ADR 0020 says the calibration grades must be the owner's, even though the dev gold set was reviewed by Claude.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Raw agreement only | Flatters a judge when one grade dominates | Balanced grades, though kappa is still safer |
| Model name as "same judge" | Misses prompt changes, the likeliest change | If the prompt were frozen by design |
| Git commit as "same judge" | Unrelated commits land in between, so it would never match and would be overridden | Never for this purpose |
| Hand-kept prompt version string | Fails silently when someone forgets to bump it | A team with a release process |
| Warn instead of block on mismatch | A check that can be talked out of a "no" stops being a check | Exploratory runs |
| Weighted kappa or a kappa interval | Not built. Stubs exist for Toby to decide. | Small n, or when 0.5 should count as nearer to 1 than to 0 |

## Evidence
- `tests/test_evals_calibration.py` pins kappa and the agreement report.
- Not measured yet: the judge's kappa. No hand grades exist, and the baseline run that they sample from has not happened. To measure it, run `scripts/calibrate_judge.py sample --n 30`, grade, then `agreement`.
- With 25 to 30 grades, kappa has a wide interval: in a simulation, kappa 0.79 from 25 grades gave a 95% bootstrap interval of [0.54, 1.00]. The calibration report now shows the interval and quadratic weighted kappa beside the gate (ADR 0029). Neither has been measured on real grades yet.

## Interview questions
1. Explain Cohen's kappa to someone who only knows percentages. Why is 90% agreement not enough?

**Your answer:**

Raw agreement is the share of identical grades. Kappa asks how much better than chance that is, using each rater's own grade frequencies: `(p_o - p_e) / (1 - p_e)`. If 90% of answers are correct and the judge says "correct" every time, it agrees 90% of the time and kappa is 0, because that is exactly the chance level for those frequencies. So 90% agreement could mean a good judge or a judge that learned nothing, and kappa tells them apart. My gate is kappa at least 0.60 on the worse of correctness and faithfulness (ADR 0016).

2. Correctness is graded 0, 0.5 or 1. What does plain kappa do with that scale, and what would weighted kappa change?

**Your answer:**

Plain kappa treats 0.5 against 1 as a complete disagreement, the same as 0 against 1, so it throws away the information that 0.5 is closer to 1. Quadratic weighted kappa penalises by squared distance: 0 vs 1 costs 1 and 0.5 vs 1 costs 0.25. I report it beside the gate (ADR 0029), but the gate stays on plain kappa. Weighted kappa is usually higher when most disagreements are near misses, so keeping the gate nominal is the stricter and pre-registered choice. Neither has been measured on real grades yet.

3. You have 25 to 30 grades. How certain can you be that the true kappa is above 0.60? How would you show it?

**Your answer:**

Not very certain. In a simulation, a kappa of 0.79 from 25 grades gave a 95% bootstrap interval of [0.54, 1.00], so the true value could be below 0.60 even with a good point estimate. I show it with `kappa_bootstrap_ci`, which resamples items (pairs of grades) and not the two lists separately, and the calibration report prints the interval next to the gate. The gate passes on the point estimate, as all gates do, but I would state the interval in the system card. With more time I would grade more than the 25 minimum to narrow it. I have no real grades yet.

4. Why is the judge fingerprint computed from a probe through the real prompt builder instead of a version number?

**Your answer:**

The fingerprint is a SHA-256 over the model id, the output cap and the messages built by the real `build_judge_messages` from fixed probe items, so a change to the system prompt or to the message layout shows up. A version string fails silently when someone forgets to bump it, and a git commit changes with unrelated commits. ADR 0028 changed the prompt, and the new fingerprint is `0b2fb3f08bbe`. It does not cover other request settings (`reasoning`, `temperature`), so if the judge call gains one, it must be added. A mismatch blocks release instead of warning, because a check that can be talked out of a "no" is not a check.

5. The owner graded without seeing the judge's verdicts. Why? And why must they see the same figure images?

**Your answer:**

If I saw the judge's verdict first I would anchor on it, which would inflate agreement. So `grade` shows the evidence without verdicts. The evidence must be the same, because if the judge saw a chart and I did not, any disagreement could come from the evidence and not from the grading. `calibrate_judge.py grade` exports the PNGs that the generator and judge saw to a local folder and prints the path next to each figure passage. ADR 0020 also says the calibration grades must be mine, even though Claude reviewed the dev gold set.

