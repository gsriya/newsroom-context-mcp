"""Scores context strategies and the claim checker against the archive's known facts."""
import json
import random
from datetime import timedelta
from pathlib import Path

from .archive import TOPICS, build_archive, fmt_date
from .claims import check
from .context import ContextBuilder, n_tokens


def figure(topic: str, n: int) -> str:
    return {"rail strike": f"{n} trains", "science": f"{n}%"}.get(topic, f"£{n} million")


def eval_context(articles, stories, budgets=(300, 600, 1200)):
    cb = ContextBuilder(articles)
    out = {}
    for strategy in ("bm25", "packed"):
        for budget in budgets:
            hit = stale_only = conflict = 0
            dup_tokens = total_tokens = 0
            used = 0
            for st in stories:
                q = f"latest {st['org']} {st['thing']} {st['topic']}"
                pack = cb.build(q, budget, strategy)
                used += pack.used_tokens
                by_id = {a.id: a for a in articles}
                # only this story's chunks count: another story can share a number by chance
                text = " ".join(c.text for c in pack.chunks if by_id[c.article_id].story_id == st["id"])
                latest = figure(st["topic"], st["versions"][-1]["n"])
                older = {figure(st["topic"], v["n"]) for v in st["versions"][:-1]} - {latest}
                has_latest = latest in text
                has_old = any(o in text for o in older)
                hit += has_latest
                stale_only += has_old and not has_latest
                conflict += has_old and has_latest
                seen = set()
                for c in pack.chunks:
                    key = next((a.version for a in articles if a.id == c.article_id), None), \
                          next((a.story_id for a in articles if a.id == c.article_id), None)
                    t = n_tokens(c.text)
                    total_tokens += t
                    if key in seen:
                        dup_tokens += t
                    seen.add(key)
            n = len(stories)
            out[f"{strategy}@{budget}"] = {
                "latest_fact_in_context": round(hit / n, 3),
                "only_stale_fact": round(stale_only / n, 3),
                "latest_and_stale_both": round(conflict / n, 3),
                "duplicate_token_share": round(dup_tokens / max(1, total_tokens), 3),
                "avg_tokens_used": round(used / n),
            }
    return out


def make_draft(st, error, rng, stories):
    v = st["versions"][-1]
    n, d, quote, person = v["n"], v["date"], v["quote"], st["person"]
    if error == "number":
        n = max(5, n + rng.choice([-1, 1]) * rng.randint(2, 9))
        while any(x["n"] == n for x in st["versions"]):
            n += 1
    elif error == "date":
        d = d + timedelta(days=rng.choice([-5, -4, 4, 5]))
        while any(x["date"] == d for x in st["versions"]):
            d += timedelta(days=1)
    elif error == "misattributed":
        person = next(o["person"] for o in rng.sample(stories, len(stories)) if o["person"] != st["person"])
    elif error == "invented":
        quote = f"We will not be making any further comment on {st['thing']}"
    _, template, _, _ = next(t for t in TOPICS if t[0] == st["topic"])
    head = template.format(org=st["org"], n=n, thing=st["thing"])
    return f"{head}, it was confirmed on {fmt_date(d)}. \"{quote},\" said {person}."


def eval_claims(articles, stories, seed=3):
    rng = random.Random(seed)
    expected = {"number": "number", "date": "date", "misattributed": "quote", "invented": "quote"}
    caught = {k: 0 for k in expected}
    total = {k: 0 for k in expected}
    clean_claims = clean_false_flags = 0
    for st in stories:
        sources = [a for a in articles if a.story_id == st["id"]]
        for error in ["none", "number", "date", "misattributed", "invented"]:
            res = check(make_draft(st, error, rng, stories), sources)
            flagged = [r for r in res if r.status != "supported"]
            if error == "none":
                clean_claims += len(res)
                clean_false_flags += len(flagged)
            else:
                total[error] += 1
                caught[error] += any(r.claim.kind == expected[error] for r in flagged)
                clean_claims += len(res) - 1
                clean_false_flags += sum(r.claim.kind != expected[error] for r in flagged)
    return {
        "planted_errors_caught": {k: f"{caught[k]}/{total[k]}" for k in expected},
        "correct_claims_wrongly_flagged": f"{clean_false_flags}/{clean_claims}",
    }


def main():
    articles, stories = build_archive()
    res = {"archive": {"articles": len(articles), "stories": len(stories),
                       "wire_duplicates": sum(a.source != "Newsdesk" for a in articles)},
           "context": eval_context(articles, stories),
           "claims": eval_claims(articles, stories)}
    Path("docs").mkdir(exist_ok=True)
    Path("docs/results.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
