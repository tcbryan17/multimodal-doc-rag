"""The real `/ask` pipeline: retrieve → rerank → figures → generate (ADR 0005, 0009, 0010)."""

import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

import psycopg

from multimodal_doc_rag.answer import renumber_markers
from multimodal_doc_rag.contracts import AskRequest, AskResponse, Citation, TraceStep
from multimodal_doc_rag.fakes import IDK
from multimodal_doc_rag.models.cost import BudgetExceededError
from multimodal_doc_rag.protocols import Embedder, Generator, Reranker
from multimodal_doc_rag.refusal import RERANK_FLOOR, decide_refusal
from multimodal_doc_rag.search import fetch_figure_pngs, hybrid_search
from multimodal_doc_rag.types import Passage

SNIPPET_CHARS = 200


def _label(label: str | None, idx: int) -> str:
    # A page with no printed number (e.g. a 10-K cover) is cited by its position instead.
    return label if label is not None else str(idx + 1)


def _snippet(content: str) -> str:
    text = re.sub(r"\s+", " ", content).strip()
    if len(text) <= SNIPPET_CHARS:
        return text
    cut = text[:SNIPPET_CHARS]
    if text[SNIPPET_CHARS] != " ":  # we cut mid-word: back up to the last space
        cut = cut.rsplit(" ", 1)[0] or cut
    return cut.rstrip() + "…"


def _citation(p: Passage) -> Citation:
    start = _label(p.page_start.label, p.page_start.idx)
    end = _label(p.page_end.label, p.page_end.idx)
    return Citation(
        doc=p.doc_title,
        page=start,
        page_end=end if end != start else None,
        snippet=_snippet(p.content),
        # Relative on purpose: the server doesn't know its public origin; the client prefixes
        # its API base. Only figure chunks have an image behind this URL.
        image_url=f"/figures/{p.chunk_id}.png" if p.kind == "figure" else None,
    )


@dataclass(frozen=True)
class PipelineRun:
    """Everything one question produced, for callers that need more than the HTTP response.

    The eval runner (ADR 0011) needs the retrieved passages themselves to score recall@k and
    to hand the judge the evidence, and the cited chunk ids to score citation accuracy. The
    API response only carries printed page labels and snippets, which can't answer either.
    """

    response: AskResponse
    passages: list[Passage]  # what the generator saw, best first (after reranking)
    cited_chunk_ids: tuple[int, ...]  # validated: always a subset of `passages`
    # The generator's own text, whose [n] markers number `passages` (the response's answer
    # is renumbered to match its citation list). The eval judge sees the passages numbered
    # the same way, so it grades this. None when no model was called.
    generated_text: str | None = None
    # chunk_id -> PNG for exactly the figure images the generator was sent. The eval judge
    # gets the same images (ADR 0017): it can't grade "is this claim supported?" for a value
    # read off a chart unless it sees the chart too.
    figures: Mapping[int, bytes] = field(default_factory=dict)
    retrieval_ms: dict[str, int] = field(default_factory=dict)


class RagPipeline:
    def __init__(
        self,
        conn: psycopg.Connection[Any],
        *,
        embedder: Embedder,
        reranker: Reranker,
        generator: Generator,
        candidates: int = 30,
        top_k: int = 5,
        send_figures: bool = True,
        refusal_floor: float | None = RERANK_FLOOR,
    ) -> None:
        self._conn = conn
        self._embedder = embedder
        self._reranker = reranker
        self._generator = generator
        self._candidates = candidates
        self._top_k = top_k
        # False only for the eval's "figure image vs description only" comparison (ADR 0011):
        # the generator then answers from the vision description alone.
        self._send_figures = send_figures
        # ADR 0025: minimum top reranker score before generation. None = no floor (the eval's
        # --no-rerank comparison, whose stand-in scores are not relevance scores).
        self._refusal_floor = refusal_floor

    def _rerank(
        self, question: str, passages: list[Passage]
    ) -> tuple[list[Passage], list[float] | None, str]:
        """The top_k passages, their reranker scores (None on the fallback path, where the
        passages still carry RRF scores that must never be compared with a reranker floor),
        and a trace detail."""
        try:
            ranked = self._reranker.rerank(question, [p.content for p in passages], self._top_k)
            kept = [replace(passages[i], score=score) for i, score in ranked[: self._top_k]]
        except BudgetExceededError:
            raise  # a spending cap must stop the run, not quietly degrade it
        except Exception as exc:  # noqa: BLE001 - reranking is an optimisation, never fatal
            # ADR 0009: fall back to hybrid (RRF) order, so a reranker outage costs quality,
            # not availability.
            return passages[: self._top_k], None, f"rerank skipped: {type(exc).__name__}"
        return kept, [p.score for p in kept], f"kept {len(kept)} of {len(passages)}"

    def ask(self, request: AskRequest) -> AskResponse:
        return self.run(request).response

    def run(self, request: AskRequest) -> PipelineRun:
        trace: list[TraceStep] = []
        t0 = time.perf_counter()

        def mark(step: str, detail: str) -> None:
            """Close the current stage: ms since the previous mark."""
            nonlocal t0
            now = time.perf_counter()
            trace.append(TraceStep(step=step, detail=detail, ms=int((now - t0) * 1000)))
            t0 = now

        retrieval_ms: dict[str, int] = {}
        candidates = hybrid_search(
            self._conn,
            request.question,
            self._embedder,
            candidates=self._candidates,
            corpus=request.corpus,
            doc_key=request.doc,
            timings_ms=retrieval_ms,
        )
        mark("retrieve", f"{len(candidates)} candidates")

        passages, rerank_scores, detail = self._rerank(request.question, candidates)
        mark("rerank", detail)

        figures = (
            fetch_figure_pngs(self._conn, [p.chunk_id for p in passages if p.kind == "figure"])
            if self._send_figures
            else {}
        )
        mark("figures", f"{len(figures)} images" + ("" if self._send_figures else " (withheld)"))

        # Refusal, check 1 of 2 (ADR 0025): no passages, or none the reranker found relevant.
        # Skipping the model saves its cost; the passages are kept so the eval still scores
        # retrieval.
        before = decide_refusal(passages, rerank_scores, None, (), floor=self._refusal_floor)
        if before.refuse:
            mark("generate", f"skipped: {before.reason}")
            return PipelineRun(
                AskResponse(answer=IDK, citations=[], trace=trace),
                passages=passages,
                cited_chunk_ids=(),
                retrieval_ms=retrieval_ms,
            )
        answer = self._generator.generate(request.question, passages, figures)
        by_id = {p.chunk_id: p for p in passages}
        # Defensive: the generator contract says ids are a subset, but never trust it blindly.
        cited = tuple(cid for cid in answer.cited_chunk_ids if cid in by_id)
        # Refusal, check 2 of 2: an answer with no valid citation is unsupported, so the
        # reader gets IDK instead. generated_text stays None so the eval judge grades what
        # the reader saw, not the discarded text.
        after = decide_refusal(
            passages, rerank_scores, answer.text, cited, floor=self._refusal_floor
        )
        if after.refuse:
            mark("generate", f"refused: {after.reason}")
            return PipelineRun(
                AskResponse(answer=IDK, citations=[], trace=trace),
                passages=passages,
                cited_chunk_ids=(),
                figures=figures,
                retrieval_ms=retrieval_ms,
            )
        citations = [_citation(by_id[cid]) for cid in cited]
        mark("generate", f"{len(citations)} citations")
        return PipelineRun(
            AskResponse(
                answer=renumber_markers(answer.text, passages, cited),
                citations=citations,
                trace=trace,
            ),
            passages=passages,
            cited_chunk_ids=cited,
            generated_text=answer.text,
            figures=figures,
            retrieval_ms=retrieval_ms,
        )
