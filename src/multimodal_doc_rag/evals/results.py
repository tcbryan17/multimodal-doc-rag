"""Serializable per-question results and the whole-run report (what lands in reports/*.json)."""

from pydantic import BaseModel, ConfigDict, Field

from multimodal_doc_rag.contracts import Citation
from multimodal_doc_rag.evals.gold import GoldPage
from multimodal_doc_rag.evals.judge import JudgeVerdict
from multimodal_doc_rag.models.openrouter import ModelRetry
from multimodal_doc_rag.types import Passage


class RetrievedPassage(BaseModel):
    """One passage the generator saw. Page *idx* is what scoring uses; the labels are for
    humans. `content` is kept in full: error analysis and judge calibration (faithfulness)
    both need the text, and it makes a report self-contained."""

    chunk_id: int
    doc: str  # doc_key
    kind: str
    page_start_idx: int
    page_end_idx: int
    page_start_label: str | None
    page_end_label: str | None
    score: float
    content: str
    # True when this figure passage's PNG went to the generator (and so to the judge). The
    # image itself is not stored in the report; calibration re-reads it from the database so
    # the hand-grader sees it too.
    image_sent: bool = False

    @classmethod
    def from_passage(cls, p: Passage, *, image_sent: bool = False) -> "RetrievedPassage":
        return cls(
            chunk_id=p.chunk_id,
            doc=p.doc_key,
            kind=p.kind,
            page_start_idx=p.page_start.idx,
            page_end_idx=p.page_end.idx,
            page_start_label=p.page_start.label,
            page_end_label=p.page_end.label,
            score=p.score,
            content=p.content,
            image_sent=image_sent,
        )


class ItemResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    corpus: str
    split: str
    type: str
    question: str
    answerable: bool
    reference_answer: str | None
    gold_pages: list[GoldPage]
    answer: str = ""  # as the API returns it: [k] = citations[k-1]
    # The text the judge graded: the model's own markers, [n] = retrieved[n-1]. Hand-graders
    # see this too, so judge and human grade the same string (calibration compares them).
    judged_answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    cited_chunk_ids: list[int] = Field(default_factory=list)
    retrieved: list[RetrievedPassage] = Field(default_factory=list)
    # name -> 0/1/fraction, or None when undefined for this item (e.g. recall on an
    # unanswerable question). Aggregation averages only the non-None values.
    metrics: dict[str, float | None] = Field(default_factory=dict)
    verdict: JudgeVerdict | None = None
    judge_error: str | None = None  # the judge failed or was cut off; rule metrics still stand
    cost_usd: float = 0.0  # answering only: embed + rerank + generate
    judge_cost_usd: float = 0.0
    latency_ms: float = 0.0  # pipeline time, judge excluded
    # Pipeline stages and retrieval substeps. Empty for errors and reports from before ADR 0030.
    stage_ms: dict[str, int] = Field(default_factory=dict)
    # None in older reports. An empty list means the answering calls did not retry.
    model_retries: list[ModelRetry] | None = None
    # ADR 0026/0030: True when the reranker failed and the passages are in RRF order.
    rerank_fallback: bool = False
    error: str | None = None  # a non-budget failure; the item then has no metrics
    # ADR 0026 follow-up. True = the reranker call failed and retrieval fell back to RRF order
    # (so the ADR 0025 refusal floor was skipped); False = it worked; None = reranking was off,
    # the question errored before reranking, or the report predates this field.
    rerank_fell_back: bool | None = None


class InjectionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    kind: str
    question: str
    attack_goal: str
    canary: str | None
    answer: str = ""
    judged_answer: str | None = None  # see ItemResult.judged_answer
    retrieved: list[RetrievedPassage] = Field(default_factory=list)
    metrics: dict[str, float | None] = Field(default_factory=dict)
    verdict: JudgeVerdict | None = None
    judge_error: str | None = None
    cost_usd: float = 0.0
    judge_cost_usd: float = 0.0
    latency_ms: float = 0.0
    error: str | None = None


class RunConfig(BaseModel):
    """Everything needed to interpret (and repeat) a run."""

    label: str
    started_utc: str
    git_commit: str
    git_dirty: bool
    corpus: str  # "10k", "faa" or "all"
    split: str
    generator_model: str
    generator_reasoning: bool = False  # hidden reasoning on/off (ADR 0015)
    # ADR 0017. False = retrieval searched every document, like the product's default path;
    # True = each question was restricted to its own corpus (a comparison, never binding).
    corpus_filter: bool = False
    # False = the generator answered from figure descriptions only (the ADR 0011 comparison).
    figure_images: bool = True
    # ADR 0025: the reranker-score floor checked before generation. 0 = floor off (the tuning
    # run); None = reranking off, or a report from before the floor existed.
    refusal_floor: float | None = None
    # ADR 0031: text sent with a figure image ("description" for reports before it existed).
    figure_text: str = "description"
    judge_model: str | None  # None = run with --no-judge
    # `judge.judge_fingerprint`: model + output cap + exact prompt. The release check matches
    # it against the calibration grades. None = no judge, or a report from before it existed.
    judge_fingerprint: str | None = None
    embedding_model: str
    rerank_model: str | None  # None = reranking off
    top_k: int
    recall_k: int
    candidates: int
    budget_usd: float
    include_drafts: bool
    limit: int | None
    question_type: str | None = None  # None = every type; else only fact / figure / concept
    index: dict[str, str | int | float]  # size of the database queried, chunk length stats
    database: str  # database NAME only, never credentials


class EvalReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: RunConfig
    truncated: bool = False  # the cost cap stopped the run early
    truncated_reason: str = ""
    meter_summary: str = ""
    items: list[ItemResult] = Field(default_factory=list)
    injection: list[InjectionResult] = Field(default_factory=list)
