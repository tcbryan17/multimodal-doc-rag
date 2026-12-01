# 0028. The judge grades against what the question asks

- **Status:** Accepted
- **Date:** 2026-12-01
- **Builds on:** 0011 (the LLM judge), 0014 (the judge model), 0019 (calibration tied to one judge). It changes the judge fingerprint before any calibration exists.

## Context
ADR 0019 ties calibration to one exact judge, identified by a fingerprint of the model, the output cap and the prompt. Any change made after calibration means re-judging and re-measuring agreement. So the rubric is settled before the dev baseline, which is the run calibration samples from.

The judge had graded only 8 easy smoke questions (all 1/1). The owner reviewed the rubric for gaps worth closing before the baseline. The main one: many reference answers carry context beyond the question ("ASIs must complete a training program at the FAA Academy in Oklahoma City, Oklahoma, which includes ..."). The rubric gives 0.5 when "a key fact is missing", so a judge may dock a correct, complete answer for leaving out context nobody asked for. This is a common way LLM judges over-penalise, and reviewers had trimmed only some references to the question.

## Options considered
- **(a) Keep the rubric as it is.** Let calibration show whether the judge disagrees with the owner. Rejected: the gap is predictable, and fixing it after calibration costs a re-judge and a new agreement measurement.
- **(b) Add one sentence scoping correctness to the question (chosen).**
- **(c) Also exempt framing sentences from faithfulness** ("Based on the sources..."). Deferred: the generator's answers are short and cited, so it may never matter. Calibration will show it if it does.
- **(d) Also state that, when a figure's text and image disagree, either one supports a claim.** Deferred: the rubric already says the image counts as part of its passage, and `faa-dev-057` and `faa-dev-061` will show whether that is enough.

## Decision
The answerable-question correctness rule in `JUDGE_SYSTEM` gains:

> Grade against what the question asks: detail in the reference that the question does not ask for is not required, and leaving it out is not a missing key fact.

A test pins the sentence. The fingerprint changes from `e2a908a51730` (the smoke runs) to `0b2fb3f08bbe`. The judge prompt is now fixed for the dev baseline, calibration and the held-out run.

## Consequences
- **The smoke reports' verdicts came from the old prompt.** They are not comparable judge evidence for calibration, and they were never meant to be.
- **Deferred options (c) and (d)** come back only if calibration shows those disagreements. Adding them then means a superseding ADR, a re-judge and a new calibration (ADR 0019).
- **Possible side effect:** the judge may now be more lenient on answers that leave out something the question did ask for. The owner's calibration grades are what measure that.
