"""Cross-script fuzzy search for Turkmen.

Queries and candidates are compared on their
:func:`pyragy.normalize.fold` keys, so a Latin query matches a Cyrillic
corpus (and typos, soft/hard-vowel slips, and ç/c-style confusions are
forgiven).

    search("ashgabat", ["Aşgabat", "Ашгабат", "Mary", "Balkan"])
    -> Aşgabat ranked first.

Distance is Damerau-Levenshtein (adds transposition to classic edit
distance), matching common Turkmen slips — swapped neighbours and a
missing diacritic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .normalize import fold


def damerau_levenshtein(a: str, b: str) -> int:
    """Optimal string alignment distance with transpositions."""
    la, lb = len(a), len(b)
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(
                d[i - 1][j] + 1,        # deletion
                d[i][j - 1] + 1,        # insertion
                d[i - 1][j - 1] + cost,  # substitution
            )
            if (
                i > 1
                and j > 1
                and a[i - 1] == b[j - 2]
                and a[i - 2] == b[j - 1]
            ):
                # transposition
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[la][lb]


def similarity(a: str, b: str) -> float:
    """Normalized similarity in ``[0, 1]`` based on edit distance."""
    if not a and not b:
        return 1.0
    dist = damerau_levenshtein(a, b)
    return 1.0 - dist / max(len(a), len(b))


@dataclass(frozen=True)
class Match:
    """One ranked hit (original, un-folded candidate text)."""

    candidate: str
    score: float
    distance: int


def search(
    query: str,
    candidates: Iterable[str],
    *,
    limit: int | None = 10,
    min_score: float = 0.0,
    max_distance: int | None = None,
) -> list[Match]:
    """Rank candidates by fuzzy, script-independent closeness.

    Parameters
    ----------
    limit:
        Keep at most this many hits (``None`` = all).
    min_score:
        Drop hits whose similarity is below this (``0.0``..``1.0``).
    max_distance:
        Drop hits whose folded edit distance exceeds this.
    """
    q = fold(query)
    results: list[Match] = []
    for cand in candidates:
        key = fold(cand)
        dist = damerau_levenshtein(q, key)
        if max_distance is not None and dist > max_distance:
            continue
        score = 1.0 - dist / max(len(q), len(key), 1)
        if score < min_score:
            continue
        results.append(Match(candidate=cand, score=score, distance=dist))
    # Best score first; ties: shorter original, then text.
    results.sort(key=lambda m: (-m.score, len(m.candidate), m.candidate))
    if limit is not None:
        results = results[:limit]
    return results


def best_match(query: str, candidates: Sequence[str]) -> Match | None:
    """Return the closest candidate, or ``None`` if there are none."""
    hits = search(query, candidates, limit=1)
    return hits[0] if hits else None
