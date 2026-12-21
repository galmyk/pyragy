import unicodedata
from importlib.metadata import version
from typing import cast, get_args

import pytest

import pyragy
from pyragy import tables
from pyragy.transliterate import ARABIC, CYRILLIC, LATIN, UNKNOWN, ScriptCode


def test_version_comes_from_package_metadata() -> None:
    assert pyragy.__version__ == version("pyragy")


def test_alphabet_inventories_match_mapping_tables() -> None:
    assert len(tables.LATIN_LETTERS) == 30
    assert len(set(tables.LATIN_LETTERS)) == 30
    assert len(tables.CYRILLIC_LETTERS) == 38
    assert len(set(tables.CYRILLIC_LETTERS)) == 38
    latin_sources = {
        src for src, _ in tables.LATIN_TO_CYRILLIC if len(src) == 1
    }
    cyrillic_sources = {src for src, _ in tables.CYRILLIC_TO_LATIN}
    assert latin_sources == set(tables.LATIN_LETTERS)
    assert cyrillic_sources == set(tables.CYRILLIC_LETTERS)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Salam", LATIN),
        ("Салам", CYRILLIC),
        ("سلام", ARABIC),
        ("Aşgabat", LATIN),
        ("123 !!!", UNKNOWN),
        ("日本語", UNKNOWN),
        ("Ελληνικά", UNKNOWN),
        ("שלום", UNKNOWN),
        ("안녕하세요", UNKNOWN),
        ("日本語 a", UNKNOWN),
        ("Hello 世界", LATIN),
    ],
)
def test_detect_script(text: str, expected: ScriptCode) -> None:
    assert pyragy.detect_script(text) == expected


def test_detect_script_tie_prefers_latin() -> None:
    assert pyragy.detect_script("Салам Salam") == LATIN


def test_script_code_matches_constants() -> None:
    assert get_args(ScriptCode) == (LATIN, CYRILLIC, ARABIC, UNKNOWN)


@pytest.mark.parametrize(
    "cyrillic,latin",
    [
        ("Салам", "Salam"),
        ("дүнйә", "dünýä"),
    ],
)
def test_cyrillic_to_latin_known(cyrillic: str, latin: str) -> None:
    assert pyragy.to_latin(cyrillic) == latin


def test_latin_to_latin_is_unchanged() -> None:
    assert pyragy.to_latin("Aşgabat") == "Aşgabat"


def test_basic_cyrillic_words() -> None:
    assert pyragy.to_latin("китап") == "kitap"
    assert pyragy.to_latin("Түркмен") == "Türkmen"
    assert pyragy.to_latin("яшыл") == "ýaşyl"


def test_latin_to_cyrillic_iotation() -> None:
    # ý + vowel digraphs collapse to single Cyrillic letters.
    assert pyragy.to_cyrillic("ýaşyl") == "яшыл"
    assert pyragy.to_cyrillic("ýyl") == "йыл"
    assert pyragy.to_cyrillic("Ýewropa") == "Европа"


def test_latin_cyrillic_roundtrip_is_lossless() -> None:
    # Native Turkmen Latin must survive a round trip through Cyrillic.
    words = [
        "salam",
        "dünýä",
        "aşgabat",
        "türkmen",
        "ýaşyl",
        "söýgi",
        "çaga",
        "žiraf",
        "ňil",
        "ata",
        "ene",
        "kitap",
        "ýyl",
    ]
    for w in words:
        cyr = pyragy.to_cyrillic(w)
        back = pyragy.to_latin(cyr)
        assert back == w, f"{w} -> {cyr} -> {back}"


def test_known_lossy_ye_roundtrip() -> None:
    # ýe maps to Cyrillic е, shared with plain e: the collision is
    # inherent, so it is documented rather than hidden.
    assert pyragy.to_cyrillic("ýer") == "ер"
    assert pyragy.to_latin("ер") == "er"


def test_case_preservation() -> None:
    assert pyragy.to_latin("САЛАМ") == "SALAM"
    assert pyragy.to_latin("Салам") == "Salam"
    assert pyragy.to_cyrillic("Ýaşyl") == "Яшыл"  # title-cased digraph
    assert pyragy.to_cyrillic("ÝAŞYL") == "ЯШЫЛ"  # all-caps digraph


def test_case_preservation_for_iotated_letters() -> None:
    assert pyragy.to_latin("Я") == "Ýa"
    assert pyragy.to_latin("Яшыл") == "Ýaşyl"
    assert pyragy.to_latin("ЯШЫЛ") == "ÝAŞYL"
    assert pyragy.to_latin("ЁЖИК") == "ÝOŽIK"


def test_lossy_letters_documented() -> None:
    # ц collapses onto с; expected and documented, assert it stays so.
    assert pyragy.to_latin("ц") == "s"
    assert pyragy.to_latin("ъ") == ""  # hard sign dropped


def test_exception_dictionary() -> None:
    from pyragy._engine import Transliterator

    # Exception values are canonical; source case is re-applied.
    t = Transliterator([("a", "X")], exceptions={"abc": "keep"}, name="t")
    assert t.convert("abc a") == "keep X"
    assert t.convert("Abc") == "Keep"  # title-cased
    assert t.convert("ABC") == "KEEP"  # all-caps


@pytest.mark.parametrize(
    "arabic,latin",
    [
        ("سَلام", "slam"),
        ("سَـلَام", "slam"),
        ("سلامـ", "slam"),
        ("يدي", "ydy"),
        ("یدی", "ydy"),
        ("ى", "y"),
        ("کتاب", "ktab"),
        ("كتاب", "ktab"),
        ("ﺳﻼﻡ", "slam"),
    ],
)
def test_arabic_normalization_before_transliteration(
    arabic: str, latin: str
) -> None:
    assert pyragy.to_latin(arabic) == latin


def test_arabic_strips_harakat_and_tatweel() -> None:
    marked = "\u0633\u064e\u0640\u0644\u064f\u0627\u0645\u064c"
    assert pyragy.to_latin(marked) == "slam"


def test_arabic_normalization_applies_on_pivot_route() -> None:
    marked = pyragy.convert("سَلام", source=ARABIC, target=CYRILLIC)
    plain = pyragy.convert("سلام", source=ARABIC, target=CYRILLIC)
    assert marked == plain


def test_arabic_is_experimental_but_runs() -> None:
    # Experimental: just assert it produces Arabic-script output
    # without crashing.
    out = pyragy.to_arabic("salam")
    assert pyragy.detect_script(out) == ARABIC


def test_convert_routes_via_pivot() -> None:
    # Cyrillic -> Arabic has no direct table; route through Latin.
    out = pyragy.convert("салам", source=CYRILLIC, target=ARABIC)
    assert pyragy.detect_script(out) == ARABIC


@pytest.mark.parametrize(
    "source,target,text",
    [
        (CYRILLIC, ARABIC, "салам"),
        (ARABIC, CYRILLIC, "سلام"),
        (LATIN, ARABIC, "salam"),
        (ARABIC, LATIN, "سلام"),
    ],
)
def test_convert_all_supported_pairs(
    source: ScriptCode, target: ScriptCode, text: str
) -> None:
    assert isinstance(pyragy.convert(text, source=source, target=target), str)


def test_convert_accepts_uppercase_script_names() -> None:
    upper_latn = cast(ScriptCode, "LATN")
    upper_cyrl = cast(ScriptCode, "CYRL")
    assert pyragy.convert("Салам", target=upper_latn) == "Salam"
    assert (
        pyragy.convert("Salam", source=upper_latn, target=upper_cyrl)
        == "Салам"
    )


def test_convert_same_script_is_noop() -> None:
    assert pyragy.convert("Салам", source=CYRILLIC, target=CYRILLIC) == "Салам"
    assert pyragy.convert("123 !!!") == "123 !!!"


def test_convert_normalizes_decomposed_input() -> None:
    decomposed_cyrillic = unicodedata.normalize("NFD", "й")
    assert decomposed_cyrillic != "й"
    assert pyragy.to_latin(decomposed_cyrillic) == "ý"
    decomposed_latin = unicodedata.normalize("NFD", "Ýaşyl")
    assert pyragy.to_cyrillic(decomposed_latin) == "Яшыл"


def test_convert_rejects_unknown_target() -> None:
    with pytest.raises(ValueError):
        pyragy.convert("Salam", target=cast(ScriptCode, "bogus"))


@pytest.mark.parametrize(
    "source,target",
    [
        (cast(ScriptCode, "bogus"), cast(ScriptCode, "bogus")),
        (cast(ScriptCode, "bogus"), LATIN),
        (LATIN, cast(ScriptCode, "bogus")),
        (UNKNOWN, UNKNOWN),
        (LATIN, UNKNOWN),
        (cast(ScriptCode, ""), LATIN),
    ],
)
def test_convert_validates_scripts_up_front(
    source: ScriptCode, target: ScriptCode
) -> None:
    with pytest.raises(ValueError):
        pyragy.convert("Salam", source=source, target=target)


def test_convert_with_unknown_source_returns_text_unchanged() -> None:
    assert pyragy.convert("Салам", source=UNKNOWN, target=LATIN) == "Салам"
