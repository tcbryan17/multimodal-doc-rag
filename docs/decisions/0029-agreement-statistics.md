# 0029. Agreement statistics beside the calibration gate: weighted kappa and a bootstrap interval

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0016 (the `judge_kappa` gate), 0019 (calibration tied to one judge). It changes no gate. **Amends:** 0024 for this stub (the owner asked Claude to write it).

## Context
The release gate `judge_kappa` is Cohen's kappa of at least 0.60, judge against owner, on the worse of correctness and faithfulness, from at least 25 hand grades. That point estimate leaves two things unsaid:
- **How noisy it is.** In a simulation with 25 grades and a kappa of 0.79, the 95% bootstrap interval was [0.54, 1.00], which reaches below the gate.
- **How close the disagreements are.** Correctness is ordinal (0, 0.5, 1), but plain kappa counts judge 1 vs human 0.5 as just as wrong as judge 1 vs human 0.

## Options considered
- **Unweighted kappa only (the status quo).** Kept as the gate, since changing it now would need a superseding ADR.
- **Weighted kappa, linear or quadratic.** Quadratic chosen for the report. It is the common default and closely tracks an intraclass correlation. Linear is easier to explain. Both are one function argument.
- **A percentile bootstrap interval on kappa (chosen).** Resample the items (judge and human grade together), recompute kappa, and take the middle 95%. It needs no formula and uses the same method as `metrics.mean_ci`.
- **An analytic standard error for kappa.** Rejected: it relies on a large-sample approximation that 25 items don't meet.
- **Gwet's AC1.** Not built. It is named in the module docstring, so a low kappa next to high raw agreement can be explained: when most answers are correct, chance agreement is high.

## Decision
- **One core function,** `agreement_stats._kappa`, computes 1 − observed / expected disagreement with a weight per pair of grades. The weights come from the grade values: 0/1 ("nominal") gives exactly Cohen's kappa, `abs` difference gives linear, and squared difference gives quadratic. A constant factor cancels, so values and level numbers give the same result.
- **The bootstrap uses the nominal weights,** so it reproduces `calibration.cohens_kappa` without importing it. A test checks that the two are equal. `calibration` imports this module, so importing back would create a cycle.
- **The interval is seeded and skips undefined resamples.** It returns `None` when kappa itself is undefined.
- **`calibrate_judge.py agreement` shows both** for each dimension, next to raw agreement and the gate kappa, with a note that neither changes the gate. Weighted kappa equals plain kappa for faithfulness, which has two grades.

## Consequences
- **A calibration can now pass the gate with an interval that reaches below 0.60.** The report shows that honestly. The verdict is still the point estimate, because that is what was pre-registered.
- **Old calibration files still load:** the new fields default to `None`.
- **Interview answer:** "raw agreement X, kappa Y because chance agreement was high, interval [lo, hi], weighted kappa Z because most disagreements were one step apart."
