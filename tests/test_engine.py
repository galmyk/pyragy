import unicodedata

from pyragy._engine import Transliterator


def test_first_registered_rule_wins() -> None:
    t = Transliterator([("a", "X"), ("a", "Y")])
    assert t.convert("a") == "X"
    empty_t = Transliterator([("a", ""), ("a", "Y")])
    assert empty_t.convert("a") == ""


def test_non_alpha_source_is_not_case_mangled() -> None:
    t = Transliterator([("!", "?")])
    assert t.convert("!") == "?"


def test_phrase_exceptions_use_longest_whole_token_match() -> None:
    t = Transliterator(
        [],
        exceptions={
            "new york": "Nýu-Ýork",
            "new york city": "Nýu-Ýork Siti",
        },
    )
    assert t.convert("new york city") == "Nýu-Ýork Siti"
    assert t.convert("New York") == "Nýu-Ýork"
    assert t.convert("NEW YORK") == "NÝU-ÝORK"
    assert t.convert("new yorker") == "new yorker"
    assert t.convert("new york, new york") == "Nýu-Ýork, Nýu-Ýork"


def test_phrase_exceptions_normalize_whitespace_and_unicode() -> None:
    decomposed_key = unicodedata.normalize("NFD", "türkmen başy")
    t = Transliterator(
        [],
        exceptions={decomposed_key: "Türkmenbaşy"},
    )
    assert t.convert("Türkmen   Başy") == "Türkmenbaşy"
    assert t.convert("TÜRKMEN\nBAŞY") == "TÜRKMENBAŞY"


def test_trie_matches_longest_rule_with_case_restoration() -> None:
    t = Transliterator([("a", "x"), ("ab", "yz"), ("b", "q")])
    assert t.convert("ab") == "yz"
    assert t.convert("Ab") == "Yz"
    assert t.convert("AB") == "YZ"
    assert t.convert("abc") == "yzc"
    assert t.convert("b") == "q"
    assert Transliterator([("a", "")]).convert("a") == ""


def test_all_caps_word_flags_handle_long_words() -> None:
    t = Transliterator([("я", "ýa")])
    assert t.convert("Я") == "Ýa"
    assert t.convert("Я" * 2000) == "ÝA" * 2000
    assert t.convert("Яя") == "Ýaýa"


def test_length_changing_lowercase_does_not_misalign_segments() -> None:
    assert Transliterator([("a", "X")]).convert("İa") == "İX"
    assert Transliterator([("i", "X")]).convert("İ") == "İ"
    assert Transliterator([("İ", "X")]).convert("İ") == "X"


def test_nfc_normalizes_exception_keys_and_input() -> None:
    composed = "й"
    decomposed = unicodedata.normalize("NFD", composed)
    assert decomposed != composed

    from_decomposed_key = Transliterator(
        [],
        exceptions={decomposed: "ý"},
    )
    assert from_decomposed_key.convert(composed) == "ý"

    from_composed_key = Transliterator(
        [],
        exceptions={composed: "ý"},
    )
    assert from_composed_key.convert(decomposed) == "ý"


def test_nfc_normalizes_rule_sources_and_input() -> None:
    composed = "й"
    decomposed = unicodedata.normalize("NFD", composed)
    t = Transliterator([(decomposed, "ý")])
    assert t.convert(composed) == "ý"


def test_phrase_exceptions_combine_with_rules_and_ignore_empty_keys() -> None:
    t = Transliterator(
        [("a", "X")],
        exceptions={"new york": "NY", "": "ignored"},
    )
    assert t.convert("a new york a") == "X NY X"
