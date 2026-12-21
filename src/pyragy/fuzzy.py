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

from collections.abc import Iterable
from dataclasses import dataclass

from .normalize import fold


def damerau_levenshtein(a: str, b: str) -> int:
    """Optimal string alignment distance with transpositions."""
    if a == b:
        return 0
    # Keep the row dimension small: memory is O(min(la, lb)).
    if len(a) < len(b):
        a, b = b, a
    la, lb = len(a), len(b)
    prev_prev: list[int] | None = None
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(
                prev[j] + 1,  # deletion
                cur[j - 1] + 1,  # insertion
                prev[j - 1] + cost,  # substitution
            )
            if (
                prev_prev is not None
                and j > 1
                and a[i - 1] == b[j - 2]
                and a[i - 2] == b[j - 1]
            ):
                # transposition
                cur[j] = min(cur[j], prev_prev[j - 2] + 1)
        prev_prev, prev = prev, cur
    return prev[lb]


def _damerau_levenshtein_within(
    a: str, b: str, max_distance: int
) -> int | None:
    """Return the OSA distance if it is <= max_distance, else None.

    Uses a banded DP and stops as soon as a row's minimum exceeds
    max_distance, avoiding the full O(len(a) * len(b)) table.
    """
    if max_distance < 0:
        return None
    if a == b:
        return 0
    if abs(len(a) - len(b)) > max_distance:
        return None
    # Keep the row dimension as small as possible.
    if len(a) < len(b):
        a, b = b, a
    la, lb = len(a), len(b)
    limit = max_distance
    inf = limit + 1

    prev_prev: list[int] | None = None
    prev = [j if j <= limit else inf for j in range(lb + 1)]
    for i in range(1, la + 1):
        cur = [inf] * (lb + 1)
        cur[0] = i if i <= limit else inf
        row_min = cur[0]
        j_start = max(1, i - limit)
        j_end = min(lb, i + limit)
        for j in range(j_start, j_end + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            value = min(
                prev[j] + 1,  # deletion
                cur[j - 1] + 1,  # insertion
                prev[j - 1] + cost,  # substitution
            )
            if (
                prev_prev is not None
                and j > 1
                and a[i - 1] == b[j - 2]
                and a[i - 2] == b[j - 1]
            ):
                value = min(value, prev_prev[j - 2] + 1)
            cur[j] = value
            if value < row_min:
                row_min = value
        if row_min > limit:
            return None
        prev_prev, prev = prev, cur
    result = prev[lb]
    return result if result <= limit else None


def similarity(a: str, b: str) -> float:
    """Normalized similarity in ``[0, 1]`` for the raw strings.

    This compares ``a`` and ``b`` exactly as given.  Use
    :func:`folded_similarity` for the script-independent comparison
    used by :func:`search`.
    """
    if not a and not b:
        return 1.0
    dist = damerau_levenshtein(a, b)
    return 1.0 - dist / max(len(a), len(b))


def folded_similarity(a: str, b: str) -> float:
    """Similarity of the folded keys used by :func:`search`."""
    return similarity(fold(a), fold(b))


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
    if limit is not None and limit < 0:
        raise ValueError("limit must be non-negative or None")
    q = fold(query)
    results: list[Match] = []
    for cand in candidates:
        key = fold(cand)
        if max_distance is not None:
            bounded = _damerau_levenshtein_within(q, key, max_distance)
            if bounded is None:
                continue
            dist = bounded
        else:
            dist = damerau_levenshtein(q, key)
        score = 1.0 - dist / max(len(q), len(key), 1)
        if score < min_score:
            continue
        results.append(Match(candidate=cand, score=score, distance=dist))
    # Best score first; ties: shorter original, then text.
    results.sort(key=lambda m: (-m.score, len(m.candidate), m.candidate))
    if limit is not None:
        results = results[:limit]
    return results


def best_match(query: str, candidates: Iterable[str]) -> Match | None:
    """Return the closest candidate, or ``None`` if there are none."""
    q = fold(query)
    best: Match | None = None
    best_rank: tuple[float, int, str] | None = None
    for cand in candidates:
        key = fold(cand)
        dist = damerau_levenshtein(q, key)
        score = 1.0 - dist / max(len(q), len(key), 1)
        match = Match(candidate=cand, score=score, distance=dist)
        rank = (-score, len(cand), cand)
        if best_rank is None or rank < best_rank:
            best = match
            best_rank = rank
    return best
