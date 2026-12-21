import unicodedata
from collections.abc import Iterator

import pytest

import pyragy
from pyragy.fuzzy import (
    _damerau_levenshtein_within,
    best_match,
    damerau_levenshtein,
    search,
    similarity,
)
from pyragy.normalize import FOLD_CACHE_SIZE, fold


def test_damerau_levenshtein() -> None:
    assert damerau_levenshtein("", "") == 0
    assert damerau_levenshtein("abc", "abc") == 0
    assert damerau_levenshtein("abc", "abd") == 1  # substitution
    assert damerau_levenshtein("ab", "ba") == 1  # transposition
    assert damerau_levenshtein("abc", "ab") == 1  # deletion
    assert damerau_levenshtein("kitten", "sitting") == 3
    # Swapping arguments must not change the distance.
    assert damerau_levenshtein("ab", "abc") == 1
    assert damerau_levenshtein("a" * 40, "a" * 38 + "bc") == 2


def test_bounded_damerau_levenshtein_matches_full_distance() -> None:
    pairs = [
        ("", ""),
        ("abc", "abc"),
        ("abc", "abd"),
        ("ab", "ba"),
        ("abc", "ab"),
        ("kitten", "sitting"),
        ("new york", "Nýu-Ýork"),
        ("a" * 12, "a" * 10 + "bc"),
    ]
    for a, b in pairs:
        exact = damerau_levenshtein(a, b)
        for limit in range(max(len(a), len(b)) + 2):
            got = _damerau_levenshtein_within(a, b, limit)
            assert got == (exact if exact <= limit else None)


def test_bounded_damerau_levenshtein_handles_negative_limit() -> None:
    assert _damerau_levenshtein_within("a", "a", -1) is None


def test_search_max_distance_matches_full_and_filters() -> None:
    cands = ["Aşgabat", "Aşgabad", "Mary", "Mari", "Balkan"]
    full = search("ashgabat", cands, limit=None)
    expected = [m for m in full if m.distance <= 2]
    assert search("ashgabat", cands, limit=None, max_distance=2) == expected
    assert search("a", ["a", "b"], max_distance=0) == [search("a", ["a"])[0]]


def test_similarity_bounds() -> None:
    assert similarity("abc", "abc") == 1.0
    assert similarity("", "") == 1.0
    assert similarity("", "abc") == 0.0
    assert 0.0 <= similarity("abc", "xyz") <= 1.0


def test_folded_similarity_matches_search_score() -> None:
    raw = similarity("ashgabat", "Ашгабат")
    folded = pyragy.folded_similarity("ashgabat", "Ашгабат")
    match = search("ashgabat", ["Ашгабат"])[0]
    assert folded == match.score == 0.875
    assert raw < folded
    assert pyragy.folded_similarity("abc", "abc") == 1.0


def test_fold_uses_bounded_lru_cache() -> None:
    fold.cache_clear()
    assert pyragy.fold("Şäher") == "saher"
    info = fold.cache_info()
    assert (info.hits, info.misses) == (0, 1)
    assert pyragy.fold("Şäher") == "saher"
    info = fold.cache_info()
    assert (info.hits, info.misses) == (1, 1)
    assert info.maxsize == FOLD_CACHE_SIZE


def test_fold_collapses_diacritics_and_scripts() -> None:
    assert fold("Şäher") == fold("шәхер")
    assert fold("Aşgabat") == "asgabat"
    assert fold("dünýä") == "dunya"


def test_fold_preserves_spaces_and_drops_punctuation() -> None:
    assert fold("Aş gabat!") == "as gabat"
    assert fold("  Şäher  ") == "  saher  "
    assert fold("’") == ""
    assert fold("...") == ""


def test_fold_handles_mixed_scripts_and_decomposed_unicode() -> None:
    assert fold("Salam Салам") == "salam salam"
    nfd_sheher = unicodedata.normalize("NFD", "Şäher")
    assert fold(nfd_sheher) == "saher"


def test_fold_normalizes_arabic_variants_and_marks() -> None:
    assert fold("سَـلَام") == fold("سلام") == "slam"
    assert fold("يدي") == fold("یدی")


def test_search_streams_candidates_without_constructing_index() -> None:
    consumed: list[bool] = []

    def candidates() -> Iterator[str]:
        consumed.append(True)
        yield "aşgabat"

    assert search("ashgabat", candidates())[0].candidate == "aşgabat"
    consumed.clear()
    with pytest.raises(ValueError):
        search("ashgabat", candidates(), limit=-1)
    assert consumed == []


def test_search_ranks_exact_first() -> None:
    cands = ["Aşgabat", "Mary", "Balkan", "Daşoguz"]
    hits = search("ashgabat", cands)
    assert hits[0].candidate == "Aşgabat"
    assert hits[0].score > 0.8


def test_search_is_cross_script() -> None:
    # Latin query against a Cyrillic corpus.
    cyr = [pyragy.to_cyrillic(w) for w in ["aşgabat", "mary", "balkan"]]
    hits = search("ashgabat", cyr)
    assert hits[0].candidate == pyragy.to_cyrillic("aşgabat")


def test_search_filters() -> None:
    cands = ["aşgabat", "mary"]
    assert search("zzzzzz", cands, max_distance=2) == []
    assert search("aşgabat", cands, min_score=0.99)[0].candidate == "aşgabat"


def test_search_index_folds_candidates_once() -> None:
    from unittest.mock import patch

    with patch("pyragy.fuzzy.fold", wraps=fold) as mocked:
        index = pyragy.SearchIndex(["Aşgabat", "Мары", "Balkan"])
        assert len(index) == 3
        assert mocked.call_count == 3
        mocked.reset_mock()
        assert index.search("ashgabat")[0].candidate == "Aşgabat"
        assert index.search("mary")[0].candidate == "Мары"
        assert mocked.call_count == 2


def test_search_index_matches_search() -> None:
    candidates = ["Aşgabat", "Мары", "Балкан", "Daşoguz"]
    index = pyragy.SearchIndex(candidates)
    for query in ("ashgabat", "mary", "zzzz"):
        assert index.search(query) == pyragy.search(query, candidates)
    assert index.search("zzzz", max_distance=1) == []
    assert index.search("ashgabat", limit=0) == []
    with pytest.raises(ValueError):
        index.search("a", limit=-1)


def test_search_index_weights_break_ties() -> None:
    candidates = ["asgabat", "aşgabat"]
    plain = pyragy.search("ashgabat", candidates)
    assert plain[0].candidate == "asgabat"

    weighted = pyragy.SearchIndex(
        candidates, weights={"aşgabat": 10, "asgabat": 1}
    ).search("ashgabat")
    assert [m.candidate for m in weighted] == ["aşgabat", "asgabat"]
    assert weighted[0].score == pytest.approx(weighted[1].score)

    positional = pyragy.SearchIndex(candidates, weights=[1, 5]).search(
        "ashgabat"
    )
    assert [m.candidate for m in positional] == ["aşgabat", "asgabat"]

    default_weight = pyragy.SearchIndex(
        candidates, weights={"aşgabat": 1}
    ).search("ashgabat")
    assert default_weight[0].candidate == "aşgabat"


def test_search_index_best_match_matches_search() -> None:
    candidates = ["asgabat", "aşgabat", "mary"]
    index = pyragy.SearchIndex(candidates)
    for query in ("ashgabat", "mary", "zzzz"):
        expected = index.search(query, limit=1)
        assert index.best_match(query) == (expected[0] if expected else None)

    weighted = pyragy.SearchIndex(
        candidates, weights={"aşgabat": 10, "asgabat": 1}
    )
    hit = weighted.best_match("ashgabat")
    assert hit is not None
    assert hit.candidate == "aşgabat"


def test_search_index_rejects_invalid_weights() -> None:
    with pytest.raises(ValueError):
        pyragy.SearchIndex(["a", "b"], weights=[1])
    with pytest.raises(ValueError):
        pyragy.SearchIndex(["a"], weights=[-1])
    with pytest.raises(ValueError):
        pyragy.SearchIndex(["a"], weights=[float("nan")])
    with pytest.raises(ValueError):
        pyragy.SearchIndex(["a"], weights=[float("inf")])


def test_search_limit() -> None:
    cands = ["a", "b", "c"]
    assert len(search("a", cands, limit=2)) == 2
    assert len(search("a", cands, limit=None)) == 3
    assert search("a", cands, limit=0) == []
    with pytest.raises(ValueError):
        search("a", cands, limit=-1)


def test_best_match() -> None:
    hit = best_match("mari", ["Mary", "Balkan"])
    assert hit is not None
    assert hit.candidate == "Mary"
    assert best_match("x", []) is None


def test_best_match_streams_candidates() -> None:
    consumed: list[bool] = []

    def candidates() -> Iterator[str]:
        consumed.append(True)
        yield "aşgabat"

    hit = best_match("ashgabat", candidates())
    assert hit is not None
    assert hit.candidate == "aşgabat"
    assert consumed == [True]


def test_best_match_preserves_search_tie_breaking() -> None:
    shorter = best_match("abc", ["abd", "ab"])
    assert shorter is not None
    assert shorter.candidate == "ab"
    exact = best_match("aşgabat", ["aşgabad", "aşgabat"])
    assert exact is not None
    assert exact.candidate == "aşgabat"
    candidates = ["abd", "ab", "abc", "xyz"]
    assert (
        best_match("abc", candidates) == search("abc", candidates, limit=1)[0]
    )
