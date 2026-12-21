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

import math
from collections.abc import Iterable, Mapping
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


def _build_match(
    query_key: str, candidate: str, candidate_key: str, distance: int
) -> Match:
    score = 1.0 - distance / max(len(query_key), len(candidate_key), 1)
    return Match(candidate=candidate, score=score, distance=distance)


def _rank_key(match: Match, weight: float) -> tuple[float, float, int, str]:
    return (
        -match.score,
        -weight,
        len(match.candidate),
        match.candidate,
    )


def _rank_entries(
    query: str,
    entries: Iterable[tuple[str, str, float]],
    *,
    limit: int | None,
    min_score: float,
    max_distance: int | None,
) -> list[Match]:
    if limit is not None and limit < 0:
        raise ValueError("limit must be non-negative or None")
    q = fold(query)
    ranked: list[tuple[Match, float]] = []
    for candidate, key, weight in entries:
        if max_distance is not None:
            bounded = _damerau_levenshtein_within(q, key, max_distance)
            if bounded is None:
                continue
            dist = bounded
        else:
            dist = damerau_levenshtein(q, key)
        match = _build_match(q, candidate, key, dist)
        if match.score < min_score:
            continue
        ranked.append((match, weight))
    # Score first; ties: weight, shorter original, then text.
    ranked.sort(key=lambda item: _rank_key(item[0], item[1]))
    if limit is not None:
        ranked = ranked[:limit]
    return [match for match, _ in ranked]


def _best_match_entries(
    query: str, entries: Iterable[tuple[str, str, float]]
) -> Match | None:
    q = fold(query)
    best: Match | None = None
    best_rank: tuple[float, float, int, str] | None = None
    for candidate, key, weight in entries:
        dist = damerau_levenshtein(q, key)
        match = _build_match(q, candidate, key, dist)
        rank = _rank_key(match, weight)
        if best_rank is None or rank < best_rank:
            best = match
            best_rank = rank
    return best


def _normalize_weights(
    candidates: list[str],
    weights: Mapping[str, float] | Iterable[float] | None,
) -> list[float]:
    if weights is None:
        values = [0.0] * len(candidates)
    elif isinstance(weights, Mapping):
        values = [
            float(weights.get(candidate, 0.0)) for candidate in candidates
        ]
    else:
        values = [float(weight) for weight in weights]
        if len(values) != len(candidates):
            raise ValueError("weights length must match candidates length")
    if any(not math.isfinite(weight) or weight < 0 for weight in values):
        raise ValueError("weights must be finite and non-negative")
    return values


class SearchIndex:
    """Pre-folded candidate corpus for repeated fuzzy searches.

    Parameters
    ----------
    candidates:
        Static iterable of candidate strings. Each candidate is folded
        once when the index is built.
    weights:
        Optional non-negative, finite weights that break ties after
        score/distance: a mapping keyed by original candidate (missing
        candidates default to ``0.0``) or an iterable aligned with
        ``candidates``. Higher weights win ties.
    """

    def __init__(
        self,
        candidates: Iterable[str],
        weights: Mapping[str, float] | Iterable[float] | None = None,
    ) -> None:
        items = list(candidates)
        weight_values = _normalize_weights(items, weights)
        self._entries: list[tuple[str, str, float]] = [
            (candidate, fold(candidate), weight)
            for candidate, weight in zip(items, weight_values, strict=True)
        ]

    def __len__(self) -> int:
        return len(self._entries)

    def search(
        self,
        query: str,
        *,
        limit: int | None = 10,
        min_score: float = 0.0,
        max_distance: int | None = None,
    ) -> list[Match]:
        """Rank indexed candidates by fuzzy closeness."""
        return _rank_entries(
            query,
            self._entries,
            limit=limit,
            min_score=min_score,
            max_distance=max_distance,
        )

    def best_match(self, query: str) -> Match | None:
        """Return the closest indexed candidate, or ``None`` if empty."""
        return _best_match_entries(query, self._entries)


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
    entries = ((cand, fold(cand), 0.0) for cand in candidates)
    return _rank_entries(
        query,
        entries,
        limit=limit,
        min_score=min_score,
        max_distance=max_distance,
    )


def best_match(query: str, candidates: Iterable[str]) -> Match | None:
    """Return the closest candidate, or ``None`` if there are none."""
    entries = ((cand, fold(cand), 0.0) for cand in candidates)
    return _best_match_entries(query, entries)
