from pyragy._engine import Transliterator


def test_first_registered_rule_wins():
    t = Transliterator([("a", "X"), ("a", "Y")])
    assert t.convert("a") == "X"


def test_non_alpha_source_is_not_case_mangled():
    t = Transliterator([("!", "?")])
    assert t.convert("!") == "?"
