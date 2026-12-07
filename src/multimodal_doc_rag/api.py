"""HTTP API: `/health`, `/ask`, `/figures` and `/stats` (contract in README and ADR 0005).

Live-hardening layers, outermost first: CORS (so browsers can read even error replies),
security headers, the request-body size limit, the request counters, then per-route guards:
per-IP rate limit, daily spend cap, API-key check. ADR 0023 records the pre-deploy review.
"""

import hmac
import logging
import threading
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool, PoolTimeout
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from multimodal_doc_rag.config import settings
from multimodal_doc_rag.contracts import AskRequest, AskResponse, Pipeline
from multimodal_doc_rag.fakes import IDK
from multimodal_doc_rag.models.adapters import (
    OpenRouterEmbedder,
    OpenRouterGenerator,
    OpenRouterReranker,
)
from multimodal_doc_rag.models.cost import BudgetExceededError, Price
from multimodal_doc_rag.models.openrouter import OpenRouterClient, OpenRouterError
from multimodal_doc_rag.pipeline import RagPipeline
from multimodal_doc_rag.ratelimit import SlidingWindowLimiter, client_ip, rate_limit_key
from multimodal_doc_rag.search import fetch_figure_pngs
from multimodal_doc_rag.spend import DailyCostMeter
from multimodal_doc_rag.stats import Stats

log = logging.getLogger("multimodal_doc_rag.api")

# EU AI Act Art. 50(2) machine-readable marking of generated text (ADR 0033, control C44).
AI_GENERATED_HEADER = "X-AI-Generated"


@dataclass
class Ops:
    """The live-hardening state, one per process. Tests swap in their own via `api.ops`."""

    ask_limiter: SlidingWindowLimiter
    figures_limiter: SlidingWindowLimiter
    meter: DailyCostMeter
    stats: Stats

    @classmethod
    def from_settings(cls) -> "Ops":
        return cls(
            ask_limiter=SlidingWindowLimiter(
                settings.rate_limit_per_minute, settings.rate_limit_per_day
            ),
            figures_limiter=SlidingWindowLimiter(settings.figures_rate_limit_per_minute),
            meter=DailyCostMeter(
                cap_usd=settings.daily_spend_cap_usd,
                prices={m: Price(i, o) for m, (i, o) in settings.model_prices.items()},
                unpriced_call_usd=settings.unpriced_call_usd,
            ),
            stats=Stats(),
        )


ops = Ops.from_settings()

# Why a lazily created module-level pool: `/health` and most tests must work with no
# database, so the pool is not opened at import or at startup. The first `/ask` that
# actually needs a connection creates it (under a lock, since FastAPI runs sync
# dependencies in a thread pool), and the lifespan below closes it on shutdown.
_pool: ConnectionPool[Any] | None = None
_pool_lock = threading.Lock()


def _configure(conn: psycopg.Connection[Any]) -> None:
    """Runs once per new pooled connection: teach it the pgvector type."""
    register_vector(conn)
    conn.commit()  # the pool requires a connection handed back in the idle state


def _get_pool() -> ConnectionPool[Any]:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = ConnectionPool(
                settings.database_url.get_secret_value(),
                min_size=1,
                max_size=settings.db_pool_max_size,
                timeout=settings.db_pool_timeout_s,
                configure=_configure,
                open=True,
            )
        return _pool


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def create_app(api_docs: bool) -> FastAPI:
    """The FastAPI app. The interactive docs exist only when `api_docs` is on (ADR 0023)."""
    return FastAPI(
        title="multimodal-doc-rag",
        lifespan=lifespan,
        docs_url="/docs" if api_docs else None,
        redoc_url="/redoc" if api_docs else None,
        openapi_url="/openapi.json" if api_docs else None,
    )


app = create_app(settings.api_docs)


@app.middleware("http")
async def count_requests(request: Request, call_next: Any) -> Response:
    """Feed the /stats counters. Counts only; it never looks at bodies or query text."""
    if request.url.path == "/stats":
        # Monitoring polls must not inflate the numbers they report.
        passthrough: Response = await call_next(request)
        return passthrough
    try:
        response: Response = await call_next(request)
    except Exception:
        ops.stats.count_response(500)  # an unhandled error is a 500 even though we re-raise
        raise
    ops.stats.count_response(response.status_code)
    return response


class BodySizeLimit:
    """Refuse oversized request bodies before anything reads them (ADR 0023).

    A plain ASGI middleware, so it runs before FastAPI parses JSON: without it a client could
    send megabytes that are read into memory before the 1,000-character check rejects them.
    It decides from `Content-Length` alone. A body-carrying request without one (chunked
    upload) gets 411; browsers' `fetch` always sends the header. The server's HTTP parser
    stops reading at the declared length, so the header can't understate the body.
    """

    BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in self.BODY_METHODS:
            raw = dict(scope["headers"]).get(b"content-length")
            if raw is None:
                await JSONResponse({"detail": "Content-Length required"}, 411)(scope, receive, send)
                return
            try:
                length = int(raw)
            except ValueError:
                length = -1
            if length < 0:
                await JSONResponse({"detail": "bad Content-Length"}, 400)(scope, receive, send)
                return
            if length > self.max_bytes:
                await JSONResponse({"detail": "request body too large"}, 413)(scope, receive, send)
                return
        await self.app(scope, receive, send)


# Sent on every response. The API returns JSON and PNGs, never HTML meant for a browser, so it
# can forbid everything a page could do: no scripts, no framing, no MIME sniffing, no referrer.
SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"strict-transport-security", b"max-age=63072000; includeSubDomains"),
)
STRICT_CSP = (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")
# Swagger UI and ReDoc are HTML pages that load scripts, so they skip the strict CSP. They
# exist only when API_DOCS is on (local development).
DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc"})


class SecurityHeaders:
    """Add SECURITY_HEADERS (and the strict CSP) to every HTTP response (ADR 0023)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        extra = list(SECURITY_HEADERS)
        if scope["path"] not in DOCS_PATHS:
            extra.append(STRICT_CSP)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


# Middleware added later wraps the earlier ones, so this order makes CORS the outermost layer
# (every reply, even a 413, carries CORS headers the site can read), then security headers,
# then the body limit, then the request counters registered above.
app.add_middleware(BodySizeLimit, max_bytes=settings.max_body_bytes)
app.add_middleware(SecurityHeaders)


def install_cors(target: FastAPI, origins: list[str]) -> None:
    """Allow the portfolio site's origin to call the API from the browser.

    No origins = add nothing, so a default deployment sends no CORS headers. GET and POST
    only (that is all the API has), no credentials (we use no cookies), and `Retry-After`
    and `X-AI-Generated` (ADR 0033) are exposed so the site's JavaScript can tell a visitor
    when to try again and can read the AI marking. Added after
    the counting middleware, so it wraps it: even 429 and 503 replies carry CORS headers,
    otherwise the browser would hide them behind an opaque network error.
    """
    if not origins:
        return
    target.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After", AI_GENERATED_HEADER],
        allow_credentials=False,
        max_age=600,
    )


install_cors(app, settings.cors_origins)


@app.exception_handler(OpenRouterError)
def model_provider_error(_: Request, exc: OpenRouterError) -> JSONResponse:
    """A model provider failure (embedding or generation) is an upstream problem: answer 502
    with a generic message instead of a bare 500. The rerank step already degrades on its own,
    and OpenRouterError messages never contain the API key, but we still don't echo them."""
    return JSONResponse(status_code=502, content={"detail": "model provider unavailable"})


@app.exception_handler(PoolTimeout)
def database_busy(_: Request, exc: PoolTimeout) -> JSONResponse:
    """Every pooled connection is in use (ADR 0023). Fail fast with 503 rather than letting
    requests pile up behind a few slow ones."""
    return JSONResponse(
        status_code=503,
        content={"detail": "server busy; try again shortly"},
        headers={"Retry-After": "5"},
    )


@app.exception_handler(BudgetExceededError)
def daily_budget_reached(_: Request, exc: BudgetExceededError) -> JSONResponse:
    """The cap tripped *during* a request (the pre-check in `require_daily_budget` passed
    just before it filled). Same reply as the pre-check; the message omits the dollar figures."""
    ops.stats.incr("budget_blocked")
    return _budget_response()


def _budget_response() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "daily demo budget reached; try again tomorrow (UTC)"},
        headers={"Retry-After": str(ops.meter.seconds_until_reset())},
    )


def _limited(decision_retry_s: int, scope: str) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail=f"too many {scope} requests from this address; try again in {decision_retry_s}s",
        headers={"Retry-After": str(decision_retry_s)},
    )


def rate_limit_ask(request: Request) -> None:
    decision = ops.ask_limiter.check(
        rate_limit_key(client_ip(request, settings.trusted_proxy_hops))
    )
    if not decision.allowed:
        ops.stats.incr("rate_limited")
        raise _limited(decision.retry_after_s, "/ask")


def rate_limit_figures(request: Request) -> None:
    decision = ops.figures_limiter.check(
        rate_limit_key(client_ip(request, settings.trusted_proxy_hops))
    )
    if not decision.allowed:
        ops.stats.incr("rate_limited")
        raise _limited(decision.retry_after_s, "/figures")


def require_daily_budget() -> None:
    """Refuse `/ask` up front once today's cap is spent, before touching the DB or models."""
    if ops.meter.exhausted():
        ops.stats.incr("budget_blocked")
        raise HTTPException(
            status_code=503,
            detail="daily demo budget reached; try again tomorrow (UTC)",
            headers={"Retry-After": str(ops.meter.seconds_until_reset())},
        )


# Output cap, also a cost guard for the live demo. Raised from 600 (ADR 0015): with hidden
# reasoning on, the reasoning alone could use up 600. Reasoning is off by default.
MAX_ANSWER_TOKENS = 1200


def _require_api_key() -> None:
    if settings.openrouter_api_key is None:
        raise HTTPException(
            status_code=503, detail="pipeline not configured: OPENROUTER_API_KEY is not set"
        )


def get_db_conn() -> Iterator[psycopg.Connection[Any]]:
    """Yield one pooled connection per request; it goes back to the pool afterwards.

    Deliberately independent of the model key: `/figures` only reads the database and must
    work without one. The key check lives on `get_pipeline` instead.
    """
    with _get_pool().connection() as conn:  # commits (or rolls back on error) on exit
        yield conn


def build_pipeline(conn: psycopg.Connection[Any], client: OpenRouterClient) -> RagPipeline:
    """The real pipeline over a connection and client. Shared with scripts/save_replay.py so the
    recorded replay comes from exactly the pipeline the API serves."""
    return RagPipeline(
        conn,
        embedder=OpenRouterEmbedder.from_settings(settings, client),
        reranker=OpenRouterReranker(client, settings.rerank_model),
        generator=OpenRouterGenerator(
            client,
            settings.generation_model,
            MAX_ANSWER_TOKENS,
            reasoning=settings.generation_reasoning,
            figure_text=settings.generation_figure_text,
        ),
    )


def get_pipeline(
    # FastAPI resolves dependencies in parameter order, so the key check runs first: with no
    # key `/ask` answers 503 without ever touching the database.
    _: None = Depends(_require_api_key),  # noqa: B008
    conn: psycopg.Connection[Any] = Depends(get_db_conn),  # noqa: B008
) -> Iterator[Pipeline]:
    """Dependency that supplies the pipeline to `/ask`.

    Dependency injection: the route does not build its own pipeline, it declares
    `Depends(get_pipeline)` and FastAPI calls this per request. Tests replace it (and
    `get_db_conn`) via `app.dependency_overrides`, e.g. to hand the pipeline the test's own
    transaction-bound connection.
    """
    # The shared meter makes every model call count against (and be stopped by) the daily cap.
    client = OpenRouterClient.from_settings(meter=ops.meter)
    try:
        yield build_pipeline(conn, client)
    finally:
        client.close()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# exclude_none: optional fields (page_end, image_url) are absent, not null.
# Route-level dependencies run before the parameter ones, in this order: rate limit, budget,
# then the API-key check inside get_pipeline. Abusers are turned away before anything costs.
@app.post(
    "/ask",
    response_model=AskResponse,
    response_model_exclude_none=True,
    dependencies=[Depends(rate_limit_ask), Depends(require_daily_budget)],
)
def ask(
    request: AskRequest,
    response: Response,
    pipeline: Pipeline = Depends(get_pipeline),  # noqa: B008
) -> AskResponse:
    # Art. 50(2) marking (ADR 0033): a header, because the body shape is a contract with the
    # site. Set on every 200, including refusals the pipeline writes without a model call.
    response.headers[AI_GENERATED_HEADER] = "true"
    t0 = time.perf_counter()
    result = pipeline.ask(request)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    is_idk = result.answer.strip() == IDK
    ops.stats.incr("asks")
    ops.stats.incr("ask_latency_ms_total", latency_ms)
    if is_idk:
        ops.stats.incr("idk_answers")
    # C20 (owner's decision, ADR 0021): log only counts and latency, never what was asked.
    log.info("ask ok latency_ms=%d citations=%d idk=%s", latency_ms, len(result.citations), is_idk)
    return result


@app.get("/stats")
def stats(request: Request) -> dict[str, object]:
    """Monitoring counters (C27), behind a bearer token. No token configured = 404, so the
    endpoint does not exist on a deployment that never opted in."""
    token = settings.stats_token
    if token is None:
        raise HTTPException(status_code=404, detail="Not Found")
    supplied = request.headers.get("authorization", "")
    expected = f"Bearer {token.get_secret_value()}"
    # compare_digest: constant-time, so response timing can't be used to guess the token.
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(
            status_code=401, detail="unauthorized", headers={"WWW-Authenticate": "Bearer"}
        )
    return {
        **ops.stats.snapshot(),
        "spend_today_usd": round(ops.meter.spent_today(), 6),
        "daily_spend_cap_usd": ops.meter.cap_usd,
    }


# Chunk ids are identity columns and are never reused, and a figure's PNG is written once at
# ingest, so the bytes behind a given URL never change. Hence "immutable" and a one-year
# max-age: browsers and CDNs may keep it forever.
FIGURE_CACHE_CONTROL = "public, max-age=31536000, immutable"


@app.get("/figures/{chunk_id}.png", dependencies=[Depends(rate_limit_figures)])
def figure(
    chunk_id: int = Path(gt=0),
    conn: psycopg.Connection[Any] = Depends(get_db_conn),  # noqa: B008
) -> Response:
    png = fetch_figure_pngs(conn, [chunk_id]).get(chunk_id)
    if png is None:
        raise HTTPException(status_code=404, detail="figure not found")
    return Response(
        content=png, media_type="image/png", headers={"Cache-Control": FIGURE_CACHE_CONTROL}
    )
