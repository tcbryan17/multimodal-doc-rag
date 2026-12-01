"""RagPipeline against a real Postgres, with fake models."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import psycopg
import pytest

from multimodal_doc_rag.answer import parse_citations
from multimodal_doc_rag.contracts import AskRequest
from multimodal_doc_rag.fakes import (
    IDK,
    CaptionFigureDescriber,
    EchoGenerator,
    HashingEmbedder,
    OverlapReranker,
    PlainTextParser,
)
from multimodal_doc_rag.ingest import ingest_document
from multimodal_doc_rag.parsing.handbook_pdf import HandbookPdfParser
from multimodal_doc_rag.pipeline import RagPipeline
from multimodal_doc_rag.types import Corpus, GeneratedAnswer, Passage, SourceInfo

pytestmark = pytest.mark.db

Conn = psycopg.Connection[Any]
EMB = HashingEmbedder()
LONG = "word " * 100 + "tail"


class BoomReranker:
    def rerank(self, query: str, documents: Sequence[str], top_n: int) -> list[tuple[int, float]]:
        raise TimeoutError("reranker down")


class SpyGenerator:
    def __init__(self, cite: tuple[int, ...] = ()) -> None:
        self.calls = 0
        self.cite = cite
        self.passages: list[Passage] = []

    def generate(
        self, question: str, passages: Sequence[Passage], figures: Mapping[int, bytes]
    ) -> GeneratedAnswer:
        self.calls += 1
        self.passages = list(passages)
        return GeneratedAnswer("answer", self.cite or (passages[0].chunk_id,))


def _ingest(conn: Conn, tmp_path: Path, key: str, corpus: Corpus, text: str) -> None:
    path = tmp_path / f"{key}.txt"
    path.write_text(text)
    src = SourceInfo(key, corpus, f"Title {key}", "file://x")
    ingest_document(
        conn, PlainTextParser(), path, src, embedder=EMB, describer=CaptionFigureDescriber()
    )


def _pipeline(conn: Conn, generator: Any = None, reranker: Any = None, **kw: Any) -> RagPipeline:
    return RagPipeline(
        conn,
        embedder=EMB,
        reranker=reranker or OverlapReranker(),
        generator=generator or EchoGenerator(),
        **kw,
    )


def test_empty_db_returns_idk_without_calling_generator(db_conn: Conn) -> None:
    gen = SpyGenerator()
    resp = _pipeline(db_conn, gen).ask(AskRequest(question="anything at all"))
    assert resp.answer == IDK
    assert resp.citations == []
    assert gen.calls == 0
    assert [t.step for t in resp.trace] == ["retrieve", "rerank", "figures", "generate"]


def test_rerank_failure_falls_back_to_hybrid_order(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure\n\nairspeed indicator")
    gen = SpyGenerator()
    resp = _pipeline(db_conn, gen, reranker=BoomReranker(), top_k=1).ask(
        AskRequest(question="altimeter pressure")
    )
    assert resp.answer == "answer"
    assert len(gen.passages) == 1
    assert resp.trace[1].step == "rerank"
    assert resp.trace[1].detail == "rerank skipped: TimeoutError"


def test_reranker_scores_replace_rrf_scores_and_top_k_applies(
    db_conn: Conn, tmp_path: Path
) -> None:
    text = "# Ch\n\nalpha one\n\nalpha two\n\nalpha three"
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, text)
    gen = SpyGenerator()
    _pipeline(db_conn, gen, top_k=2).ask(AskRequest(question="alpha"))
    assert len(gen.passages) <= 2
    assert all(p.score == 1.0 for p in gen.passages)  # OverlapReranker: full overlap


def test_filters_passed_through(db_conn: Conn, tmp_path: Path) -> None:
    # Texts must differ: ingestion de-duplicates on the file hash.
    _ingest(db_conn, tmp_path, "faa-doc", Corpus.FAA, "# Ch\n\nshared topic words")
    _ingest(db_conn, tmp_path, "tenk-doc", Corpus.TEN_K, "# Ch\n\nshared topic words again")
    gen = SpyGenerator()
    pipe = _pipeline(db_conn, gen)
    pipe.ask(AskRequest(question="shared topic", corpus="faa"))
    assert {p.doc_key for p in gen.passages} == {"faa-doc"}
    pipe.ask(AskRequest(question="shared topic", doc="tenk-doc"))
    assert {p.doc_key for p in gen.passages} == {"tenk-doc"}


def test_citation_fields_and_labels(db_conn: Conn, tmp_path: Path) -> None:
    # Two pages (labels "1" and "2"), each a long paragraph, so the snippet must be trimmed.
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, f"# Ch\n\n{LONG}\f{LONG}")
    resp = _pipeline(db_conn).ask(AskRequest(question="word tail"))
    assert resp.citations
    c = resp.citations[0]
    assert c.doc == "Title a"
    assert c.page == "1"
    assert c.page_end is None or c.page_end == "2"
    assert c.image_url is None
    assert len(c.snippet) <= 201
    assert c.snippet.endswith("…")
    assert c.snippet.rstrip("…").endswith("word")  # trimmed at a word boundary


def test_trace_has_four_timed_steps(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter")
    resp = _pipeline(db_conn).ask(AskRequest(question="altimeter"))
    assert [t.step for t in resp.trace] == ["retrieve", "rerank", "figures", "generate"]
    assert all(isinstance(t.ms, int) and t.ms >= 0 for t in resp.trace)
    assert resp.trace[0].detail == "1 candidates"


def test_unknown_cited_ids_are_ignored(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter")
    resp = _pipeline(db_conn, SpyGenerator(cite=(999999,))).ask(AskRequest(question="altimeter"))
    assert resp.citations == []


class SpyFiguresGenerator(SpyGenerator):
    """Also records the `figures` argument, to prove the pipeline hands over the PNGs."""

    def __init__(self) -> None:
        super().__init__()
        self.figures: dict[int, bytes] = {}

    def generate(
        self, question: str, passages: Sequence[Passage], figures: Mapping[int, bytes]
    ) -> GeneratedAnswer:
        self.figures = dict(figures)
        return super().generate(question, passages, figures)


def test_figure_passages_get_image_url_and_generator_gets_their_pngs(
    db_conn: Conn, mini_handbook_pdf: Path
) -> None:
    src = SourceInfo("mini-phak", Corpus.FAA, "Mini Handbook", "file://mini.pdf")
    ingest_document(
        db_conn,
        HandbookPdfParser(),
        mini_handbook_pdf,
        src,
        embedder=EMB,
        describer=CaptionFigureDescriber(),
    )
    spy = SpyFiguresGenerator()
    question = "Lift versus angle of attack airspeed indicator"
    _pipeline(db_conn, spy, top_k=10).ask(AskRequest(question=question))

    figure_ids = {p.chunk_id for p in spy.passages if p.kind == "figure"}
    assert figure_ids
    assert any(p.kind != "figure" for p in spy.passages)
    # The generator receives PNG bytes for figure passages only.
    assert set(spy.figures) == figure_ids
    assert all(png.startswith(b"\x89PNG") for png in spy.figures.values())

    # Cite every passage: figure citations carry a relative image_url, text ones do not.
    spy.cite = tuple(p.chunk_id for p in spy.passages)
    resp = _pipeline(db_conn, spy, top_k=10).ask(AskRequest(question=question))
    assert len(resp.citations) == len(spy.passages)
    for passage, citation in zip(spy.passages, resp.citations, strict=True):
        expected = f"/figures/{passage.chunk_id}.png" if passage.kind == "figure" else None
        assert citation.image_url == expected


def test_run_reports_the_figures_sent_and_can_withhold_them(
    db_conn: Conn, mini_handbook_pdf: Path
) -> None:
    src = SourceInfo("mini-phak", Corpus.FAA, "Mini Handbook", "file://mini.pdf")
    ingest_document(
        db_conn,
        HandbookPdfParser(),
        mini_handbook_pdf,
        src,
        embedder=EMB,
        describer=CaptionFigureDescriber(),
    )
    request = AskRequest(question="Lift versus angle of attack airspeed indicator")

    # run() hands back exactly the images the generator saw, so the eval judge can be shown
    # the same evidence (ADR 0017).
    spy = SpyFiguresGenerator()
    run = _pipeline(db_conn, spy, top_k=10).run(request)
    assert run.figures and dict(run.figures) == spy.figures

    # The "description only" comparison (ADR 0011): figure passages are still retrieved and
    # cited, but no image goes to the generator, and the trace says so.
    spy = SpyFiguresGenerator()
    pipeline = RagPipeline(
        db_conn,
        embedder=EMB,
        reranker=OverlapReranker(),
        generator=spy,
        top_k=10,
        send_figures=False,
    )
    run = pipeline.run(request)
    assert any(p.kind == "figure" for p in spy.passages)
    assert spy.figures == {} and run.figures == {}
    figures_step = next(t for t in run.response.trace if t.step == "figures")
    assert figures_step.detail == "0 images (withheld)"


def test_run_exposes_passages_and_validated_cited_ids(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure\n\nairspeed indicator")
    # 999999 is not one of the passages: run() must drop it, exactly as the citations do.
    gen = SpyGenerator(cite=(999999,))
    run = _pipeline(db_conn, gen).run(AskRequest(question="altimeter pressure"))
    assert run.passages and run.passages == gen.passages
    assert run.cited_chunk_ids == ()
    assert run.response.citations == []


def test_run_and_ask_agree(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure\n\nairspeed indicator")
    pipe = _pipeline(db_conn)
    req = AskRequest(question="altimeter pressure")
    run, resp = pipe.run(req), pipe.ask(req)
    assert run.response.answer == resp.answer
    assert [c.snippet for c in run.response.citations] == [c.snippet for c in resp.citations]
    assert run.cited_chunk_ids == (run.passages[0].chunk_id,)


def test_run_with_no_passages(db_conn: Conn) -> None:
    run = _pipeline(db_conn).run(AskRequest(question="anything at all"))
    assert run.passages == [] and run.cited_chunk_ids == ()
    assert run.response.answer == IDK


class MarkerGenerator:
    """Cites the 2nd passage first, as a real model writes markers: by prompt position."""

    def generate(
        self, question: str, passages: Sequence[Passage], figures: Mapping[int, bytes]
    ) -> GeneratedAnswer:
        text = "Second source [2]. First source [1]."
        return GeneratedAnswer(text, parse_citations(text, passages))


def test_answer_markers_match_the_citation_list(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure setting")
    _ingest(db_conn, tmp_path, "b", Corpus.FAA, "# Ch\n\naltimeter pressure check")
    run = _pipeline(db_conn, MarkerGenerator()).run(AskRequest(question="altimeter pressure"))
    assert len(run.passages) >= 2
    # [2] is cited first, so it becomes citation 1 in the list the reader sees.
    assert run.response.answer == "Second source [1]. First source [2]."
    assert run.cited_chunk_ids == (run.passages[1].chunk_id, run.passages[0].chunk_id)
    # The judge keeps the model's own numbering, which matches the passages it is shown.
    assert run.generated_text == "Second source [2]. First source [1]."


# --- refusal (ADR 0025): the floor before generation, the citation check after ----------


class LowReranker:
    """Every passage scores below the refusal floor: retrieval found nothing relevant."""

    def rerank(self, query: str, documents: Sequence[str], top_n: int) -> list[tuple[int, float]]:
        return [(i, 0.01) for i in range(min(top_n, len(documents)))]


class UncitedGenerator(SpyGenerator):
    """Answers without citing anything, as a model answering from memory would."""

    def generate(
        self, question: str, passages: Sequence[Passage], figures: Mapping[int, bytes]
    ) -> GeneratedAnswer:
        super().generate(question, passages, figures)
        return GeneratedAnswer("Revenue was 5.", ())


def test_low_rerank_score_refuses_without_calling_generator(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure")
    gen = SpyGenerator()
    run = _pipeline(db_conn, gen, reranker=LowReranker()).run(AskRequest(question="altimeter"))
    assert gen.calls == 0
    assert run.response.answer == IDK and run.response.citations == []
    assert run.passages  # kept, so the eval still scores retrieval
    assert run.response.trace[-1].detail == "skipped: below rerank floor"


def test_floor_off_lets_low_scores_through(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure")
    gen = SpyGenerator()
    pipe = _pipeline(db_conn, gen, reranker=LowReranker(), refusal_floor=None)
    assert pipe.ask(AskRequest(question="altimeter")).answer == "answer"
    assert gen.calls == 1


def test_uncited_answer_becomes_idk(db_conn: Conn, tmp_path: Path) -> None:
    _ingest(db_conn, tmp_path, "a", Corpus.FAA, "# Ch\n\naltimeter pressure")
    gen = UncitedGenerator()
    run = _pipeline(db_conn, gen).run(AskRequest(question="altimeter pressure"))
    assert gen.calls == 1  # the model was asked: this is the check after generation
    assert run.response.answer == IDK and run.response.citations == []
    assert run.cited_chunk_ids == ()
    assert run.generated_text is None  # the judge grades what the reader saw
    assert run.response.trace[-1].detail == "refused: no valid citations"
    assert [t.step for t in run.response.trace] == ["retrieve", "rerank", "figures", "generate"]
