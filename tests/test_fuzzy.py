import unicodedata

import pytest

import pyragy
from pyragy.fuzzy import best_match, damerau_levenshtein, search, similarity
from pyragy.normalize import fold


def test_damerau_levenshtein():
    assert damerau_levenshtein("", "") == 0
    assert damerau_levenshtein("abc", "abc") == 0
    assert damerau_levenshtein("abc", "abd") == 1  # substitution
    assert damerau_levenshtein("ab", "ba") == 1  # transposition
    assert damerau_levenshtein("abc", "ab") == 1  # deletion
    assert damerau_levenshtein("kitten", "sitting") == 3
    # Swapping arguments must not change the distance.
    assert damerau_levenshtein("ab", "abc") == 1
    assert damerau_levenshtein("a" * 40, "a" * 38 + "bc") == 2


def test_similarity_bounds():
    assert similarity("abc", "abc") == 1.0
    assert similarity("", "") == 1.0
    assert similarity("", "abc") == 0.0
    assert 0.0 <= similarity("abc", "xyz") <= 1.0


def test_fold_collapses_diacritics_and_scripts():
    assert fold("Şäher") == fold("шәхер")
    assert fold("Aşgabat") == "asgabat"
    assert fold("dünýä") == "dunya"


def test_fold_preserves_spaces_and_drops_punctuation():
    assert fold("Aş gabat!") == "as gabat"
    assert fold("  Şäher  ") == "  saher  "
    assert fold("’") == ""
    assert fold("...") == ""


def test_fold_handles_mixed_scripts_and_decomposed_unicode():
    assert fold("Salam Салам") == "salam salam"
    nfd_sheher = unicodedata.normalize("NFD", "Şäher")
    assert fold(nfd_sheher) == "saher"


def test_fold_normalizes_arabic_variants_and_marks():
    assert fold("سَـلَام") == fold("سلام") == "slam"
    assert fold("يدي") == fold("یدی")


def test_search_ranks_exact_first():
    cands = ["Aşgabat", "Mary", "Balkan", "Daşoguz"]
    hits = search("ashgabat", cands)
    assert hits[0].candidate == "Aşgabat"
    assert hits[0].score > 0.8


def test_search_is_cross_script():
    # Latin query against a Cyrillic corpus.
    cyr = [pyragy.to_cyrillic(w) for w in ["aşgabat", "mary", "balkan"]]
    hits = search("ashgabat", cyr)
    assert hits[0].candidate == pyragy.to_cyrillic("aşgabat")


def test_search_filters():
    cands = ["aşgabat", "mary"]
    assert search("zzzzzz", cands, max_distance=2) == []
    assert search("aşgabat", cands, min_score=0.99)[0].candidate == "aşgabat"


def test_search_limit():
    cands = ["a", "b", "c"]
    assert len(search("a", cands, limit=2)) == 2
    assert len(search("a", cands, limit=None)) == 3
    assert search("a", cands, limit=0) == []
    with pytest.raises(ValueError):
        search("a", cands, limit=-1)


def test_best_match():
    assert best_match("mari", ["Mary", "Balkan"]).candidate == "Mary"
    assert best_match("x", []) is None
