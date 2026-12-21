import unicodedata

from pyragy._engine import Transliterator


def test_first_registered_rule_wins():
    t = Transliterator([("a", "X"), ("a", "Y")])
    assert t.convert("a") == "X"


def test_non_alpha_source_is_not_case_mangled():
    t = Transliterator([("!", "?")])
    assert t.convert("!") == "?"


def test_phrase_exceptions_use_longest_whole_token_match():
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


def test_phrase_exceptions_normalize_whitespace_and_unicode():
    decomposed_key = unicodedata.normalize("NFD", "türkmen başy")
    t = Transliterator(
        [],
        exceptions={decomposed_key: "Türkmenbaşy"},
    )
    assert t.convert("Türkmen   Başy") == "Türkmenbaşy"
    assert t.convert("TÜRKMEN\nBAŞY") == "TÜRKMENBAŞY"


def test_phrase_exceptions_combine_with_rules_and_ignore_empty_keys():
    t = Transliterator(
        [("a", "X")],
        exceptions={"new york": "NY", "": "ignored"},
    )
    assert t.convert("a new york a") == "X NY X"
