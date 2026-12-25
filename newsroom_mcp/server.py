"""MCP server exposing the archive tools to an agent (Claude Code, Cursor, any MCP client).

Run:  python -m newsroom_mcp.server        (stdio transport)
"""
from mcp.server.mcpserver import MCPServer

from .archive import build_archive
from .claims import check
from .context import ContextBuilder

ARTICLES, _ = build_archive()
BUILDER = ContextBuilder(ARTICLES)
BY_ID = {a.id: a for a in ARTICLES}

server = MCPServer("newsroom-context", instructions=(
    "Tools for a newsroom agent. Call build_context before answering a question about a story, "
    "and check_claims on any draft before showing it to an editor. Newer chunks supersede older ones."))


@server.tool()
def search_archive(query: str, limit: int = 5) -> list[dict]:
    """Find archive articles most relevant to the query (BM25)."""
    scores = BUILDER.bm25.scores(query)
    top = sorted(range(len(scores)), key=lambda i: -scores[i])[:limit]
    return [{"id": ARTICLES[i].id, "date": ARTICLES[i].date.isoformat(), "source": ARTICLES[i].source,
             "headline": ARTICLES[i].headline, "score": round(scores[i], 2)} for i in top if scores[i] > 0]


@server.tool()
def build_context(query: str, budget_tokens: int = 600, strategy: str = "packed") -> dict:
    """Return the context an agent should read for this query, within a token budget.
    'packed' keeps one copy of the newest version of each story; 'bm25' is the plain baseline."""
    pack = BUILDER.build(query, budget_tokens, strategy)
    return {"context": pack.render(), "used_tokens": pack.used_tokens, "dropped_duplicates": pack.dropped_duplicates,
            "articles": [c.article_id for c in pack.chunks]}


@server.tool()
def check_claims(draft: str, source_ids: list[str]) -> list[dict]:
    """Check every figure, date and quote in a draft against the given source articles."""
    sources = [BY_ID[i] for i in source_ids if i in BY_ID]
    return [r.model_dump() for r in check(draft, sources)]


if __name__ == "__main__":
    server.run()
