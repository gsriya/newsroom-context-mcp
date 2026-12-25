# newsroom-context-mcp

![CI](https://github.com/gsriya/newsroom-context-mcp/actions/workflows/ci.yml/badge.svg)

An MCP server that gives a newsroom AI agent two things it needs before it writes anything:
**the right context** (newest version of each story, no duplicate wire copies, inside a token budget)
and **a fact check of its draft** (every figure, date and quote checked against the sources).

Built in Python with Pydantic models and the official MCP Python SDK, so it plugs into Claude Code,
Cursor or any MCP client. Tests and an evaluation run on every push.

> **Honest scope:** the archive is **synthetic**: 60 invented stories, 373 articles, 193 of them
> near-duplicate wire copies, with figures revised between versions. All people and organisations are
> made up. That way every result can be scored against known truth. It is a prototype of the idea,
> not a production newsroom system.

## Why

When a story changes (a budget revised, a strike called off), the archive holds every version and
several wire copies of each. An agent that just takes the most relevant chunks fills its prompt with
duplicates and **old figures**, and will confidently report a number that has since changed.

## Tools (MCP)

| Tool | What it does |
|---|---|
| `search_archive(query, limit)` | BM25 search over the archive |
| `build_context(query, budget_tokens, strategy)` | The context the agent should read. `packed` groups copies and versions of a story, keeps one copy of the newest, labels each chunk with date and source, and fills the budget by relevance. `bm25` is the plain baseline. |
| `check_claims(draft, source_ids)` | Extracts money/percent figures, dates and attributed quotes from a draft, then marks each `supported`, `unsupported`, or `misattributed` (the quote exists but someone else said it), with the evidence article |

## Results (`docs/results.json`)

**Context engineering**: one question per story, asking for its latest figure:

| Strategy @ budget | Latest figure in context | Only an out-of-date figure | Duplicate tokens | Avg tokens |
|---|---|---|---|---|
| BM25 @ 300 | 55% | 41.7% | 25% | 237 |
| BM25 @ 600 | 88% | 8.3% | 41% | 535 |
| BM25 @ 1200 | 98% | 1.7% | 45% | 1152 |
| **Packed @ 300** | **100%** | **0%** | **0%** | 242 |
| Packed @ 1200 | 100% | 0% | 0% | 972 |

At the same 300-token budget, plain BM25 left the agent with **only an out-of-date figure for 42% of
stories**. Even at 1,200 tokens nearly half of its tokens were repeated wire copies, and the old and new figures
were both in the prompt for 98% of stories, leaving the model to guess which one is current.

**Claim checking**: 60 correct drafts, plus 240 drafts each with one planted error:

| Planted error | Caught |
|---|---|
| Wrong figure | 60 / 60 |
| Wrong date | 60 / 60 |
| Quote given to the wrong person | 60 / 60 |
| Invented quote | 60 / 60 |
| Correct claims wrongly flagged | 0 / 660 |

## Limitations (what would break on real copy)

- Stories are grouped by headline with figures removed. Real wires reword headlines, so production
  would need the CMS story ID or embedding similarity. That is the first thing I would change.
- The claim checker only matches figures, dates and quotes **exactly as written**. Paraphrased quotes,
  "£1.2bn" vs "£1,200 million", and claims with no number need normalisation or an LLM judge.
- Scores are perfect because the data is synthetic and clean. The useful finding is the size of the
  failure in the baseline, not the 100%.

## Run it

```bash
pip install -r requirements.txt
pytest -q                          # 8 tests, including the MCP tool list
python -m newsroom_mcp.evaluate    # writes docs/results.json
python -m newsroom_mcp.server      # MCP server over stdio
```

Example MCP client config:

```json
{ "mcpServers": { "newsroom-context": { "command": "python", "args": ["-m", "newsroom_mcp.server"] } } }
```

## Layout

```
newsroom_mcp/archive.py    synthetic archive: stories, revisions, wire copies
newsroom_mcp/context.py    BM25, story grouping, budgeted context packing
newsroom_mcp/claims.py     figure/date/quote extraction and source check
newsroom_mcp/server.py     MCP server (search_archive, build_context, check_claims)
newsroom_mcp/evaluate.py   scoring against known facts
tests/                     pytest
```

Built by Sriya Gurrawar (MSc Cloud Computing, University of East London).
