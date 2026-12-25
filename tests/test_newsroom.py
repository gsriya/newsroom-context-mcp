import asyncio
from datetime import date

from newsroom_mcp.archive import build_archive
from newsroom_mcp.claims import check, extract
from newsroom_mcp.context import ContextBuilder, story_key
from newsroom_mcp.models import Article

ARTS, STORIES = build_archive()


def art(i, body, story=0, v=0, d=date(2026, 10, 1), src="Newsdesk", head="Kestrel Council approves £40 million budget"):
    return Article(id=i, story_id=story, version=v, date=d, source=src, headline=head, body=body)


def test_story_key_ignores_figures_and_updates():
    assert story_key("Kestrel Council approves £40 million budget") == story_key("Kestrel Council approves £52 million budget")


def test_packed_keeps_only_newest_version_and_one_copy():
    old = art("a1", "Kestrel Council approved £40 million for roads.", v=0, d=date(2026, 10, 1))
    wire = art("a2", "Kestrel Council approved £40 million for roads, officials confirmed.", v=0, d=date(2026, 10, 1), src="Wire 1")
    new = art("a3", "UPDATE: Kestrel Council approved £52 million for roads.", v=1, d=date(2026, 10, 4),
              head="Kestrel Council approves £52 million budget")
    other = art("a4", "Pellow Motors sold more vans.", story=1, head="Pellow Motors profits rise")
    pack = ContextBuilder([old, wire, new, other]).build("Kestrel Council roads budget", 600, "packed")
    ids = [c.article_id for c in pack.chunks]
    assert ids == ["a3"] and pack.dropped_duplicates == 2


def test_budget_is_respected():
    cb = ContextBuilder(ARTS)
    for strategy in ("bm25", "packed"):
        assert cb.build("council budget roads", 300, strategy).used_tokens <= 300


def test_packed_finds_latest_figure_for_every_story():
    cb = ContextBuilder(ARTS)
    for st in STORIES[:20]:
        text = cb.build(f"latest {st['org']} {st['thing']} {st['topic']}", 300, "packed").render()
        assert str(st["versions"][-1]["n"]) in text


def test_extract_finds_numbers_dates_and_quotes():
    c = extract('Council agreed £12 million on 3 October 2026. "We listened," said Ada Finch.')
    assert [x.kind for x in c] == ["number", "date", "quote"] and c[2].speaker == "Ada Finch"


def test_check_flags_wrong_number_and_misattributed_quote():
    src = [art("s1", 'The council agreed £12 million on 3 October 2026. "We listened," said Ada Finch, the leader.')]
    res = check('The council agreed £15 million on 3 October 2026. "We listened," said Tom Wells.', src)
    status = {r.claim.kind: r.status for r in res}
    assert status == {"number": "unsupported", "date": "supported", "quote": "misattributed"}
    assert "Ada Finch" in res[-1].note


def test_check_passes_a_correct_draft():
    src = [art("s1", 'The council agreed £12 million on 3 October 2026. "We listened," said Ada Finch, the leader.')]
    assert all(r.status == "supported" for r in check('£12 million was agreed on 3 October 2026. "We listened," said Ada Finch.', src))


def test_mcp_server_tools():
    from newsroom_mcp import server
    tools = asyncio.run(server.server.list_tools())
    assert {t.name for t in tools} == {"search_archive", "build_context", "check_claims"}
    out = server.build_context("Northbridge Council budget", 300)
    assert out["used_tokens"] <= 300 and out["context"]
