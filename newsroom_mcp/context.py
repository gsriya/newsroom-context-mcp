"""Context engineering: choosing what goes into an agent's prompt under a token budget."""
import math
import re
from collections import Counter

from .models import Article, Chunk, ContextPack

WORD = re.compile(r"[a-z0-9£%]+")


def tokens(text: str) -> list[str]:
    return WORD.findall(text.lower())


def n_tokens(text: str) -> int:
    return int(len(text.split()) * 1.3)   # rough LLM token estimate


class BM25:
    def __init__(self, docs: list[str], k1=1.5, b=0.75):
        self.docs = [tokens(d) for d in docs]
        self.avg = sum(map(len, self.docs)) / len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        N = len(self.docs)
        self.idf = {t: math.log(1 + (N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(d) for d in self.docs]
        self.k1, self.b = k1, b

    def scores(self, query: str) -> list[float]:
        q = tokens(query)
        out = []
        for d, tf in zip(self.docs, self.tf):
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg))
            out.append(s)
        return out


def shingles(text: str, k: int = 5) -> set:
    w = tokens(text)
    return {" ".join(w[i:i + k]) for i in range(max(1, len(w) - k + 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / max(1, len(a | b))


def story_key(headline: str) -> str:
    """Same story across updates and wire copies: the headline without figures."""
    return " ".join(w for w in tokens(headline) if not re.search(r"\d", w))


class ContextBuilder:
    def __init__(self, articles: list[Article]):
        self.articles = articles
        self.texts = [f"{a.headline}. {a.body}" for a in articles]
        self.bm25 = BM25(self.texts)
        self.newest = max(a.date for a in articles)

    def _chunk(self, i: int, score: float) -> Chunk:
        a = self.articles[i]
        return Chunk(article_id=a.id, date=a.date, source=a.source, text=a.body, score=round(score, 3))

    def build(self, query: str, budget: int = 600, strategy: str = "packed") -> ContextPack:
        s = self.bm25.scores(query)
        order = sorted(range(len(s)), key=lambda i: -s[i])
        picked, used, dropped = [], 0, 0

        if strategy == "bm25":
            # Baseline: most relevant chunks first until the budget runs out.
            for i in order:
                if s[i] <= 0:
                    break
                t = n_tokens(self.texts[i])
                if used + t > budget:
                    break
                picked.append(self._chunk(i, s[i])); used += t

        elif strategy == "packed":
            # 1) take a wider candidate pool, 2) group copies and versions of the same story
            #    (same headline once figures are removed), 3) keep only the newest version
            #    and one copy of it, 4) add stories in order of relevance until the budget is used.
            pool = [i for i in order[:60] if s[i] > 0]
            groups = {}
            for i in pool:
                key = story_key(self.articles[i].headline)
                groups.setdefault(key, []).append(i)
            ranked = sorted(groups.values(), key=lambda g: -max(s[i] for i in g))
            for g in ranked:
                newest = max(g, key=lambda i: (self.articles[i].date, self.articles[i].source == "Newsdesk"))
                dropped += len(g) - 1
                t = n_tokens(self.texts[newest])
                if used + t > budget:
                    continue
                picked.append(self._chunk(newest, s[newest])); used += t
        else:
            raise ValueError(f"unknown strategy {strategy}")

        return ContextPack(query=query, strategy=strategy, budget_tokens=budget, used_tokens=used,
                           chunks=picked, dropped_duplicates=dropped)
