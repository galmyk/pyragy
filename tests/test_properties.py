import unicodedata
from typing import cast, get_args

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st
from hypothesis.strategies import DrawFn

import pyragy
from pyragy import tables
from pyragy.fuzzy import best_match, damerau_levenshtein, similarity
from pyragy.transliterate import (
    ARABIC,
    CYRILLIC,
    LATIN,
    UNKNOWN,
    ScriptCode,
)

LATIN_WORDS = st.lists(st.sampled_from(tables.LATIN_LETTERS), max_size=25).map(
    "".join
)

_CYRILLIC_LOSSY = set("цщъьэ")
_CYRILLIC_SAFE = [
    ch for ch in tables.CYRILLIC_LETTERS if ch not in _CYRILLIC_LOSSY
]
CYRILLIC_WORDS = st.lists(st.sampled_from(_CYRILLIC_SAFE), max_size=25).map(
    "".join
)

_ARABIC_CHARS = list("سلاميىیکتب") + [
    "\u064e",  # fatha
    "\u064f",  # damma
    "\u0650",  # kasra
    "\u0652",  # sukun
    "\u0651",  # shadda
    "\u0670",  # superscript alef
    "\u0640",  # tatweel
]
ARABIC_WORDS = st.lists(st.sampled_from(_ARABIC_CHARS), max_size=20).map(
    "".join
)


@st.composite
def mixed_case_latin(draw: DrawFn) -> str:
    chars = draw(st.lists(st.sampled_from(tables.LATIN_LETTERS), max_size=20))
    flags = draw(
        st.lists(st.booleans(), min_size=len(chars), max_size=len(chars))
    )
    return "".join(
        ch.upper() if flag else ch
        for ch, flag in zip(chars, flags, strict=True)
    )


@given(LATIN_WORDS)
def test_latin_cyrillic_roundtrip_full_alphabet(text: str) -> None:
    assume("ýe" not in text)
    assert pyragy.to_latin(pyragy.to_cyrillic(text)) == text


@given(CYRILLIC_WORDS)
def test_cyrillic_latin_roundtrip_native_alphabet(text: str) -> None:
    # й + а/о/у/е is represented by я/ё/ю/е in Turkmen Cyrillic;
    # these sequences are not native orthography and collapse by design.
    assume(not any(pair in text for pair in ("йа", "йо", "йу", "йе")))
    assert pyragy.to_cyrillic(pyragy.to_latin(text)) == text


@given(LATIN_WORDS)
def test_cyrillic_case_patterns_preserve_word_case(text: str) -> None:
    cyr = pyragy.to_cyrillic(text)
    assert pyragy.to_cyrillic(text.upper()) == cyr.upper()
    assert pyragy.to_cyrillic(text.capitalize()) == cyr.capitalize()


@given(mixed_case_latin())
def test_mixed_case_latin_converts_consistently(text: str) -> None:
    assume("ýe" not in text.lower())
    cyr = pyragy.to_cyrillic(text)
    assert cyr.lower() == pyragy.to_cyrillic(text.lower())
    assert pyragy.to_latin(cyr).lower() == text.lower()


@given(
    st.lists(
        st.sampled_from(tables.LATIN_LETTERS), min_size=1, max_size=20
    ).map("".join),
    st.sampled_from(("lower", "title", "upper")),
)
def test_random_word_case_styles_roundtrip(word: str, style: str) -> None:
    assume("ýe" not in word)
    if style == "lower":
        cased = word
    elif style == "title":
        cased = word.capitalize()
    else:
        cased = word.upper()
    # All-caps digraphs become one Cyrillic letter, which title-cases
    # on the way back by design.
    assume(not (style == "upper" and word in {"ýa", "ýo", "ýu"}))
    assert pyragy.to_latin(pyragy.to_cyrillic(cased)) == cased


@given(LATIN_WORDS)
def test_nfd_and_nfc_latin_inputs_are_equivalent(text: str) -> None:
    nfc = unicodedata.normalize("NFC", text)
    nfd = unicodedata.normalize("NFD", text)
    assert pyragy.to_cyrillic(nfd) == pyragy.to_cyrillic(nfc)
    assert pyragy.fold(nfd) == pyragy.fold(nfc)


@given(CYRILLIC_WORDS)
def test_nfd_and_nfc_cyrillic_inputs_are_equivalent(
    text: str,
) -> None:
    nfc = unicodedata.normalize("NFC", text)
    nfd = unicodedata.normalize("NFD", text)
    assert pyragy.to_latin(nfd) == pyragy.to_latin(nfc)
    assert pyragy.fold(nfd) == pyragy.fold(nfc)


@given(ARABIC_WORDS)
def test_nfd_and_nfc_arabic_inputs_are_equivalent(
    text: str,
) -> None:
    nfc = unicodedata.normalize("NFC", text)
    nfd = unicodedata.normalize("NFD", text)
    assert pyragy.to_latin(nfd) == pyragy.to_latin(nfc)
    assert pyragy.fold(nfd) == pyragy.fold(nfc)


@given(st.text(max_size=25))
def test_arbitrary_unicode_text_does_not_raise(text: str) -> None:
    assert pyragy.detect_script(text) in get_args(ScriptCode)
    for convert in (
        pyragy.to_latin,
        pyragy.to_cyrillic,
        pyragy.to_arabic,
        pyragy.fold,
    ):
        assert isinstance(convert(text), str)


@given(st.text(min_size=1, max_size=12))
def test_convert_rejects_invalid_script_codes(value: str) -> None:
    assume(value.lower() not in {LATIN, CYRILLIC, ARABIC, UNKNOWN})
    with pytest.raises(ValueError):
        pyragy.convert("Salam", source=cast(ScriptCode, value))
    with pytest.raises(ValueError):
        pyragy.convert("Salam", target=cast(ScriptCode, value))


@given(st.text(max_size=20), st.text(max_size=20))
def test_similarity_invariants(a: str, b: str) -> None:
    score = similarity(a, b)
    assert 0.0 <= score <= 1.0
    assert score == pytest.approx(similarity(b, a))
    assert damerau_levenshtein(a, b) == damerau_levenshtein(b, a)
    denominator = max(len(a), len(b))
    if denominator == 0:
        assert score == 1.0
    else:
        distance = damerau_levenshtein(a, b)
        assert score == pytest.approx(1.0 - distance / denominator)


@given(
    st.text(max_size=10),
    st.lists(st.text(max_size=10), max_size=10),
)
def test_best_match_agrees_with_search(
    query: str, candidates: list[str]
) -> None:
    expected = pyragy.search(query, candidates, limit=1)
    expected_match = expected[0] if expected else None
    assert best_match(query, candidates) == expected_match
    index = pyragy.SearchIndex(candidates)
    assert index.best_match(query) == expected_match


@given(st.text(max_size=20), st.text(max_size=20))
def test_folded_similarity_matches_folded_keys(a: str, b: str) -> None:
    score = pyragy.folded_similarity(a, b)
    assert score == similarity(pyragy.fold(a), pyragy.fold(b))
    assert 0.0 <= score <= 1.0
    assert score == pytest.approx(pyragy.folded_similarity(b, a))


@given(
    st.text(max_size=10),
    st.lists(st.text(max_size=10), max_size=8),
)
def test_search_index_agrees_with_search(
    query: str, candidates: list[str]
) -> None:
    index = pyragy.SearchIndex(candidates)
    assert index.search(query) == pyragy.search(query, candidates)
    assert index.search(query, limit=None, max_distance=2) == pyragy.search(
        query, candidates, limit=None, max_distance=2
    )


def test_empty_input_behavior() -> None:
    assert pyragy.detect_script("") == UNKNOWN
    for fn in (pyragy.to_latin, pyragy.to_cyrillic, pyragy.to_arabic):
        assert fn("") == ""
    assert pyragy.fold("") == ""
    assert pyragy.search("", []) == []
    assert pyragy.best_match("", []) is None
    assert pyragy.damerau_levenshtein("", "") == 0
    assert pyragy.similarity("", "") == 1.0
    assert best_match("", []) is None
