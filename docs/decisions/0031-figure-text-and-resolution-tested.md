# 0031. Figure text and render resolution: both tested, neither adopted

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0008 (figures), 0030 (baseline follow-ups). It changes no default.

## Context
ADR 0030 found two wrong figure answers that a prompt rule didn't fix:
- **`faa-dev-057`:** with the image alone the generator reads 40%, which is correct. With the stored (wrong) description beside it, it says 20%.
- **`faa-dev-061`:** the generator misreads the airspeed dial even from the image alone (170 to 200 kt, against about 160).

The owner chose to try (i) sending figure **captions instead of descriptions** with the image, measured before adopting it, and (a) checking whether the **render resolution** explained 061.

## What was measured
**(a) Resolution.** Figure 8-8 was re-rendered at 300 dpi (1005 × 860 px, against 436 × 373 px stored at 130 dpi; the 130 dpi re-render matched the stored PNG byte for byte). With caption plus image, the generator read 170 to 175 kt at both resolutions. At full size the callout's leader line runs through the "160" numeral, so the reading is genuinely hard. **Resolution is not the cause.** No figure was re-rendered.

**(i) Caption instead of description.** A switch was built: `GENERATION_FIGURE_TEXT` (`description` | `caption`) and `run_eval.py --figure-text`. `answer.figure_caption` takes the text after the last blank line of a figure chunk, which ingest stores as `description + blank line + caption`. Retrieval always uses the full text. On the 13 FAA figure questions:

| | description (`20261201T191430Z-figures-trust-image`) | caption (`20261201T192706Z-figures-caption-only`) |
|---|---|---|
| correctness | **0.85** | 0.73 |
| faithfulness | **1.00** | 0.77 |
| citation accuracy | **0.94** | 0.80 |
| numeric match | **0.83** | 0.75 |

Three table reads got worse without their descriptions (`051`, `052`, `058`). `061` improved from 0 to 0.5 (170 kt). `057` still said 20%, now backed by a text passage. **Descriptions help the generator on most figures.** With 13 items the differences are noisy, but they all point the same way.

## Decision
- **Keep `description` as the default.** The switch stays as a documented comparison, like `--no-figure-images`.
- **Keep rule 7** (trust the image when text and image disagree, ADR 0030). It costs nothing and changed no correct answer.
- **No figure is re-rendered.**
- **`faa-dev-057` and `faa-dev-061` stay in the dev set as known failures,** recorded as a limitation for the system card. A confidently wrong vision description can override what the generator would read from the image. Some dials are hard for the generator to read at all.

## Options left for later
- **Re-describe figures with a stronger vision model, or describe twice and flag disagreements.** This targets the cause, wrong descriptions, and costs a re-description pass over 458 figures.
- **Exclude chart reads from claims the system makes,** or answer with a range. This is a product decision.

## Consequences
- **Figure correctness on dev stays about 0.85.** The binding held-out run will measure it again on chapters 11, 13 and 15.
- **Every report records which figure text was sent** ("text with figure images").
