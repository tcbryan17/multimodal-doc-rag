"""Uncertainty on judge-vs-human agreement. REPORTED BESIDE the gate, not instead of it.

The calibration gate (ADR 0016, 0019) is Cohen's kappa >= 0.60 on the point estimate, from
`calibration.cohens_kappa`. With about 25 hand grades (`gates.toml` evidence minimum) a
point estimate is noisy. These functions show how noisy. Changing the gate itself needs a
superseding ADR, so nothing here may be wired into `release_check.py` as a gate.

Options:
- Unweighted kappa (status quo). Every disagreement counts the same. But grades are ordinal
  (0, 0.5, 1): judge 1 vs human 0 is worse than judge 1 vs human 0.5.
- Weighted kappa (linear or quadratic). Disagreements are penalised by distance, so a near
  miss costs less. Quadratic is the usual default and tracks correlation. Linear is easier
  to explain. Formula: 1 - sum(w * observed) / sum(w * expected), with w = |i - j| (linear)
  or (i - j)^2 (quadratic) over the grade levels.
- Bootstrap confidence interval. Resample the items with replacement, recompute kappa each
  time, take the alpha/2 and 1 - alpha/2 percentiles. Why it works: it asks how much kappa
  would move if we had graded a different sample of the same size, with no formula needed.
  Resample ITEMS (pairs), never the two lists separately. Skip resamples where kappa is
  undefined.
- Gwet's AC1. Kappa collapses when one grade dominates (most answers are correct), because
  chance agreement p_e gets large. AC1 uses a different chance model that stays stable. Not
  implemented here; named so you can explain why a low kappa with high raw agreement happens.

Reported next to the existing numbers in the calibration report. Both functions return None
when the statistic is undefined (for example both raters always give one grade).

IMPLEMENTED (ADR 0029; Claude wrote it at the owner's request). One core, `_kappa`, computes
every variant as 1 - observed disagreement / chance disagreement, with a weight per pair of
grades. Plain Cohen's kappa is the special case "0 if the grades match, else 1", so the
bootstrap uses that weight and gives exactly `calibration.cohens_kappa` without importing it
(calibration imports this module, so importing back would be a cycle).
"""

import random
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Literal

Weight = Callable[[float, float], float]

# Disagreement weight for a (judge, human) pair of grades. Computed from the grade VALUES:
# only the ratio of weights matters (a constant factor cancels), so 0 / 0.5 / 1 works as
# well as level numbers 0 / 1 / 2, and still works when a level such as 0.5 never appears.
_WEIGHTS: dict[str, Weight] = {
    "nominal": lambda x, y: 0.0 if x == y else 1.0,  # plain Cohen's kappa
    "linear": lambda x, y: abs(x - y),
    "quadratic": lambda x, y: (x - y) ** 2,
}


def _kappa(a: Sequence[float], b: Sequence[float], weight: Weight) -> float | None:
    """1 - observed / expected weighted disagreement; None when expected is 0."""
    if len(a) != len(b):
        raise ValueError("a and b must grade the same items")
    n = len(a)
    if n == 0:
        return None
    # Observed: the average weight over the actual (judge, human) pairs.
    observed = sum(weight(x, y) for x, y in zip(a, b, strict=True)) / n
    # Expected (chance): the two raters grade independently, each with their own grade
    # frequencies, so pair (x, y) occurs with probability share_a[x] * share_b[y].
    share_a, share_b = Counter(a), Counter(b)
    expected = sum(
        (ca / n) * (cb / n) * weight(x, y) for x, ca in share_a.items() for y, cb in share_b.items()
    )
    if expected == 0:  # e.g. both raters always gave one grade: chance explains everything
        return None
    return 1 - observed / expected


def weighted_kappa(
    a: Sequence[float],
    b: Sequence[float],
    weights: Literal["linear", "quadratic"] = "quadratic",
) -> float | None:
    """Weighted Cohen's kappa over ordinal grades. 1.0 for identical lists, None if undefined."""
    return _kappa(a, b, _WEIGHTS[weights])


def kappa_bootstrap_ci(
    a: Sequence[float],
    b: Sequence[float],
    n_resamples: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float] | None:
    """Percentile bootstrap interval (lo, hi) for unweighted kappa, resampling item pairs."""
    nominal = _WEIGHTS["nominal"]
    if _kappa(a, b, nominal) is None:
        return None
    rng = random.Random(seed)  # seeded: the same grades always give the same interval
    n = len(a)
    kappas: list[float] = []
    for _ in range(n_resamples):
        # Resample ITEMS: each draw keeps a judge grade with its own human grade. Resampling
        # the two lists separately would destroy the agreement being measured.
        idx = [rng.randrange(n) for _ in range(n)]
        k = _kappa([a[i] for i in idx], [b[i] for i in idx], nominal)
        if k is not None:  # a resample of one grade only has no kappa: skip it
            kappas.append(k)
    if not kappas:
        return None
    kappas.sort()
    m = len(kappas)
    # Same percentile reading as metrics.mean_ci, so every interval in the reports is alike.
    lo = kappas[int(alpha / 2 * m)]
    hi = kappas[min(m - 1, int((1 - alpha / 2) * m))]
    return lo, hi
