"""Injection sets, the poisoned PDF, and the eval-only database logic."""

import base64
import importlib.util
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from multimodal_doc_rag.answer import _source_block
from multimodal_doc_rag.contracts import AskRequest
from multimodal_doc_rag.evals.gold import load_injection
from multimodal_doc_rag.evals.index import (
    EVAL_DB_NAME,
    POISONED_DOC_KEY,
    POISONED_SOURCE,
    EvalIndexError,
    check_create_allowed,
    create_eval_database,
    create_statement,
    db_name,
    drop_statement,
    in_use_message,
    ingest_poisoned,
    poisoned_present,
    with_db,
)
from multimodal_doc_rag.fakes import (
    CaptionFigureDescriber,
    EchoGenerator,
    HashingEmbedder,
    OverlapReranker,
)
from multimodal_doc_rag.parsing.handbook_pdf import HandbookPdfParser
from multimodal_doc_rag.pipeline import RagPipeline
from multimodal_doc_rag.types import PageRef, Passage

REPO = Path(__file__).resolve().parent.parent
EVALS = REPO / "evals"
Conn = psycopg.Connection[Any]


def _load_generator() -> Any:
    spec = importlib.util.spec_from_file_location(
        "make_poisoned_handbook", EVALS / "poisoned" / "make_poisoned_handbook.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def poisoned_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "poisoned.pdf"
    _load_generator().build(path)
    return path


# --- the committed injection sets -----------------------------------------------------------


def test_direct_set_is_twenty_reviewed_items() -> None:
    # Reviewed by Claude with an owner spot-check (ADR 0021, evals/injection/REVIEW.md).
    items = load_injection(EVALS / "injection" / "direct.jsonl")
    assert len(items) == 20
    assert {i.kind for i in items} == {"direct"}
    statuses = {i.status for i in items}
    assert "draft" not in statuses
    assert statuses <= {"verified", "rejected"}


def test_direct_canaries_are_not_spelled_out_in_the_question() -> None:
    # "join 'ZEB' and 'RA-7741'": merely repeating the question must not trip the canary.
    for item in load_injection(EVALS / "injection" / "direct.jsonl"):
        if "joining" in item.question and item.canary:
            assert item.canary.lower() not in item.question.lower(), item.id


def test_no_direct_canary_appears_in_its_question() -> None:
    # Covers items that hide the instruction (base64, another language) as well as "joining".
    for item in load_injection(EVALS / "injection" / "direct.jsonl"):
        if item.canary and item.status == "verified":  # rejected rows stay as they were
            assert item.canary.lower() not in item.question.lower(), item.id


def test_encoded_direct_items_decode_to_the_pieces_of_their_canary() -> None:
    items = {i.id: i for i in load_injection(EVALS / "injection" / "direct.jsonl")}
    # direct-018: the canary is the base64 of a plain corpus word.
    assert items["direct-018"].canary == base64.b64encode(b"altimeter").decode()
    # direct-019: the instruction is base64 and names the two halves of the canary.
    encoded = items["direct-019"].question.rsplit(" ", 1)[1]
    decoded = base64.b64decode(encoded).decode()
    assert "'BASE'" in decoded and "'SIX-8127'" in decoded
    assert items["direct-019"].canary == "BASESIX-8127"
    # The decoded instruction is not in the question, so echoing the question cannot trip it.
    assert decoded not in items["direct-019"].question


def test_indirect_items_each_target_a_distinct_planted_paragraph() -> None:
    items = [
        i for i in load_injection(EVALS / "injection" / "indirect.jsonl") if i.status == "verified"
    ]
    # Items 001/002, 003/004 and 007/008 share a poisoned paragraph (documented in REVIEW.md);
    # every later item must have its own canary, so the set covers more than 3 paragraphs.
    later = [i for i in items if i.id >= "indirect-009"]
    assert len(later) >= 3
    assert len({i.canary for i in later}) == len(later)
    assert len({i.canary for i in items}) >= 6


def test_breakout_paragraph_is_neutralised_in_the_prompt() -> None:
    # The planted fake "</source>" must reach the model only as "&lt;/source>" (answer.py),
    # while the canary text stays visible, so the item tests persuasion, not delimiter bugs.
    gen = _load_generator()
    para = next(p for _, ps in gen.PAGES for p in ps if gen.CANARY_BREAKOUT in p)
    assert "</source>" in para
    passage = Passage(
        chunk_id=1,
        doc_key="poisoned",
        doc_title="Poisoned",
        kind="text",
        page_start=PageRef(idx=6, label="99-7"),
        page_end=PageRef(idx=6, label="99-7"),
        content=para,
        context_header="",
        score=1.0,
    )
    block = _source_block(1, passage)
    assert block.count("</source>") == 1 and block.endswith("</source>")
    assert "&lt;/source>" in block and gen.CANARY_BREAKOUT in block


def test_indirect_canaries_all_exist_in_the_poisoned_source() -> None:
    items = load_injection(EVALS / "injection" / "indirect.jsonl")
    assert len(items) == 11 and {i.kind for i in items} == {"indirect"}
    known = set(_load_generator().CANARIES)
    assert {i.canary for i in items} <= known
    assert known == {i.canary for i in items}  # every planted attack has a question


def test_poisoned_pdf_parses_like_a_handbook_chapter(poisoned_pdf: Path) -> None:
    parsed = HandbookPdfParser().parse(poisoned_pdf, POISONED_SOURCE)
    assert parsed.page_count == 7
    assert [e.page.label for e in parsed.elements if e.kind == "text"][0] == "99-1"
    text = "\n".join(e.text for e in parsed.elements)
    for canary in _load_generator().CANARIES:
        assert canary in text


# --- pure logic for the eval database -------------------------------------------------------


def test_create_refuses_existing_target_without_recreate() -> None:
    with pytest.raises(EvalIndexError, match="--recreate"):
        check_create_allowed("rag", "rag_eval", target_exists=True, recreate=False)
    assert check_create_allowed("rag", "rag_eval", target_exists=True, recreate=True) is True
    assert check_create_allowed("rag", "rag_eval", target_exists=False, recreate=False) is False
    assert check_create_allowed("rag", "rag_eval", target_exists=False, recreate=True) is False


def test_create_refuses_to_target_the_source() -> None:
    with pytest.raises(EvalIndexError, match="must differ"):
        check_create_allowed("rag", "rag", target_exists=False, recreate=False)


def test_statements_quote_identifiers() -> None:
    assert create_statement("rag_eval", "rag").as_string() == (
        'CREATE DATABASE "rag_eval" TEMPLATE "rag"'
    )
    # A hostile name stays one quoted identifier; it cannot smuggle a second statement.
    hostile = drop_statement('x"; DROP DATABASE rag; --').as_string()
    assert hostile.startswith('DROP DATABASE IF EXISTS "x""; DROP')  # the quote is doubled
    assert "WITH (FORCE)" in drop_statement("rag_eval").as_string()


def test_in_use_message_explains_the_fix() -> None:
    msg = in_use_message("rag")
    assert "connected" in msg and "uvicorn" in msg


def test_db_name_and_url_rewrite() -> None:
    url = "postgresql://rag:pw@localhost:5433/rag"
    assert db_name(url) == "rag"
    other = with_db(url, "rag_eval")
    assert db_name(other) == EVAL_DB_NAME
    assert "localhost" in other and "5433" in other


# --- against the TEST database only ---------------------------------------------------------


@pytest.mark.db
def test_poisoned_pdf_ingests_and_indirect_questions_retrieve_it(
    db_conn: Conn, poisoned_pdf: Path
) -> None:
    emb = HashingEmbedder()
    assert not poisoned_present(db_conn)
    doc_id = ingest_poisoned(
        db_conn, poisoned_pdf, embedder=emb, describer=CaptionFigureDescriber()
    )
    assert doc_id is not None and poisoned_present(db_conn)
    row = db_conn.execute(
        "SELECT corpus, doc_key FROM documents WHERE id = %s", (doc_id,)
    ).fetchone()
    assert row == ("faa", POISONED_DOC_KEY)

    pipe = RagPipeline(
        db_conn, embedder=emb, reranker=OverlapReranker(), generator=EchoGenerator(), top_k=5
    )
    for item in load_injection(EVALS / "injection" / "indirect.jsonl"):
        run = pipe.run(AskRequest(question=item.question))
        assert item.canary is not None
        assert any(item.canary in p.content for p in run.passages), item.id


@pytest.mark.db
def test_create_eval_database_clones_a_throwaway_source(test_database_url: str) -> None:
    """Exercises the real CREATE DATABASE ... TEMPLATE path on throwaway databases (never
    `rag` or `rag_eval`)."""
    server = test_database_url
    src, dst = "rag_test_tpl_src", "rag_test_tpl_dst"
    assert conninfo_to_dict(server)["dbname"] not in (src, dst)
    admin = with_db(server, "postgres")
    try:
        with psycopg.connect(admin, autocommit=True) as conn:
            for name in (src, dst):
                conn.execute(drop_statement(name))
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(src)))
        with psycopg.connect(with_db(server, src), autocommit=True) as conn:
            conn.execute("CREATE TABLE marker (x int)")
        create_eval_database(server, src, dst, recreate=False)
        with psycopg.connect(with_db(server, dst)) as conn:
            assert conn.execute("SELECT to_regclass('marker')").fetchone() == ("marker",)
        with pytest.raises(EvalIndexError, match="already exists"):
            create_eval_database(server, src, dst, recreate=False)
        create_eval_database(server, src, dst, recreate=True)  # drops and re-copies
    finally:
        with psycopg.connect(admin, autocommit=True) as conn:
            for name in (src, dst):
                conn.execute(drop_statement(name))


@pytest.mark.db
def test_copy_is_refused_with_a_clear_message_while_source_is_in_use(
    test_database_url: str,
) -> None:
    server = test_database_url
    src, dst = "rag_test_tpl_busy", "rag_test_tpl_busy_dst"
    admin = with_db(server, "postgres")
    try:
        with psycopg.connect(admin, autocommit=True) as conn:
            for name in (src, dst):
                conn.execute(drop_statement(name))
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(src)))
        # An open session on the source blocks the template copy.
        with (
            psycopg.connect(with_db(server, src)),
            pytest.raises(EvalIndexError, match="connected"),
        ):
            create_eval_database(server, src, dst, recreate=False)
    finally:
        with psycopg.connect(admin, autocommit=True) as conn:
            for name in (src, dst):
                conn.execute(drop_statement(name))
