"""Keyword retrieval over policy chunks: BM25 on accent-folded words and word pairs."""

import math
import re
import unicodedata
from collections import Counter

STOPWORDS = frozenset(
    {
        *("la", "va", "cua", "co", "khong", "the", "nao", "bao", "nhieu", "duoc", "cho"),
        *("cac", "nhung", "mot", "trong", "khi", "de", "hay", "thi", "ma", "o", "ve", "voi"),
        *("toi", "em", "anh", "chi", "gi", "sao", "ai", "nay", "do"),
    }
)
_WORD = re.compile(r"[a-z0-9]+")
K1 = 1.5
B = 0.75


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()


def tokens(text: str) -> list[str]:
    words = [w for w in _WORD.findall(fold(text)) if w not in STOPWORDS]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]


def chunk_text(text: str, target: int = 900, minimum: int = 300) -> list[str]:
    """Group lines into chunks of about `target` characters, preferring paragraph breaks."""
    chunks: list[str] = []
    cur: list[str] = []
    size = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            if size >= minimum:
                chunks.append("\n".join(cur))
                cur, size = [], 0
            continue
        while len(line) > target:  # very long line: cut at a space
            cut = line.rfind(" ", 0, target) or target
            cut = cut if cut > 0 else target
            cur.append(line[:cut])
            chunks.append("\n".join(cur))
            cur, size = [], 0
            line = line[cut:].strip()
        cur.append(line)
        size += len(line) + 1
        if size >= target:
            chunks.append("\n".join(cur))
            cur, size = [], 0
    if cur:
        chunks.append("\n".join(cur))
    return [c for c in chunks if c.strip()]


def rank(query: str, docs: list[str], top_k: int = 4) -> list[tuple[int, float]]:
    """Return (index, score) of the best documents, best first, dropping zero scores."""
    q_terms = set(tokens(query))
    if not q_terms or not docs:
        return []
    doc_tokens = [Counter(tokens(d)) for d in docs]
    n = len(docs)
    avg_len = sum(sum(c.values()) for c in doc_tokens) / n or 1.0
    df = Counter(t for c in doc_tokens for t in c if t in q_terms)
    scored: list[tuple[int, float]] = []
    for i, c in enumerate(doc_tokens):
        length = sum(c.values())
        score = 0.0
        for t in q_terms:
            f = c.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * length / avg_len))
        if score > 0:
            scored.append((i, score))
    scored.sort(key=lambda t: t[1], reverse=True)
    return scored[:top_k]
