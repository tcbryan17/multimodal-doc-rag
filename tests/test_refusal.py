"""Contract tests for `refusal.decide_refusal`: the option-independent invariants, then
option (d) (ADR 0025): the reranker-score floor before generation plus the citation check."""

import pytest

from multimodal_doc_rag.fakes import IDK
from multimodal_doc_rag.refusal import RERANK_FLOOR, RefusalDecision, decide_refusal
from multimodal_doc_rag.types import PageRef, Passage


def passage(cid: int, score: float = 1.0) -> Passage:
    return Passage(
        chunk_id=cid,
        doc_key="d1",
        doc_title="d1",
        kind="text",
        page_start=PageRef(0, "1"),
        page_end=PageRef(0, "1"),
        content="text",
        context_header="",
        score=score,
    )


def test_decision_is_frozen() -> None:
    d = RefusalDecision(refuse=True, reason="x")
    with pytest.raises(AttributeError):
        d.refuse = False  # type: ignore[misc]


def test_no_passages_refuses() -> None:
    assert decide_refusal([], None, None, []).refuse is True


def test_no_passages_refuses_with_scores_too() -> None:
    assert decide_refusal([], [], None, []).refuse is True


def test_reason_is_non_empty() -> None:
    d = decide_refusal([], None, None, [])
    assert d.reason.strip()


def test_answer_with_valid_citation_is_not_refused() -> None:
    # Holds for every option: strong passage, cited answer. Use a high score so a floor passes.
    ps = [passage(1, 0.99)]
    assert decide_refusal(ps, [0.99], "Revenue was 5 [1].", [1]).refuse is False


def test_idk_answer_is_not_turned_into_a_different_refusal_reason() -> None:
    # The model's own IDK has no citations. Whatever you choose, the decision must not crash.
    d = decide_refusal([passage(1)], [0.9], IDK, [])
    assert isinstance(d, RefusalDecision)


def test_fallback_path_without_scores_does_not_crash() -> None:
    d = decide_refusal([passage(1)], None, "Revenue was 5 [1].", [1])
    assert isinstance(d, RefusalDecision)


# Option (d): the floor (b) before generation.


def test_low_top_score_refuses_before_generation() -> None:
    d = decide_refusal([passage(1, 0.01)], [0.01], None, [])
    assert d.refuse is True
    assert d.reason == "below rerank floor"


def test_floor_uses_the_best_score_not_the_first() -> None:
    assert decide_refusal([passage(1), passage(2)], [0.01, 0.9], None, []).refuse is False


def test_score_at_the_floor_passes() -> None:
    assert decide_refusal([passage(1)], [RERANK_FLOOR], None, []).refuse is False


def test_strong_retrieval_passes_before_generation() -> None:
    assert decide_refusal([passage(1, 0.99)], [0.99], None, []).refuse is False


def test_fallback_path_skips_the_floor() -> None:
    # RRF scores (~0.03) would fail any reranker floor, so None must mean "no floor".
    assert decide_refusal([passage(1, 0.03)], None, None, []).refuse is False


def test_floor_off_never_refuses_on_score() -> None:
    assert decide_refusal([passage(1)], [0.0], None, [], floor=None).refuse is False


# Option (d): the citation check (c) after generation.


def test_uncited_non_idk_answer_refuses() -> None:
    d = decide_refusal([passage(1, 0.9)], [0.9], "Revenue was 5.", [])
    assert d.refuse is True
    assert d.reason == "no valid citations"


def test_model_idk_is_not_overridden() -> None:
    d = decide_refusal([passage(1)], [0.9], IDK, [])
    assert d.refuse is False
    assert d.reason == "model abstained"


def test_uncited_answer_refuses_on_the_fallback_path_too() -> None:
    assert decide_refusal([passage(1)], None, "Revenue was 5.", []).refuse is True
