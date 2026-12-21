"""Transliteration tables for Turkmen writing systems.

These tables encode the *official Turkmenistan* alphabets:

* **Latin** (since 1993/1999, 30 letters) — the modern standard.
* **Cyrillic** (Soviet era, still widely seen) — 38 letters.
* **Perso-Arabic** (used by Turkmen communities in Iran/Afghanistan) —
  EXPERIMENTAL here; see the caveats below.

Everything is lowercase: the engine restores case automatically.  Each
mapping is intentionally explicit (no clever loops) so a Turkmen speaker
can read, audit, and correct a single line without understanding code.

Round-trip guarantees
---------------------
``latin -> cyrillic -> latin`` is loss-less for native orthography
*except* ``ýe``: it maps to Cyrillic ``е`` and comes back as ``e``
(``е`` also spells plain ``e``, so the reverse is inherently ambiguous).
``cyrillic -> latin -> cyrillic`` is loss-less *except* for letters
that exist only for Russian loanwords (ц, щ, ъ, ь, э), documented as
lossy below.
"""

from __future__ import annotations

# --- Alphabet inventories (for reference / validation) ---------------

LATIN_LETTERS = list("abçdeäfghijžklmnňoöprsştuüwyýz")
CYRILLIC_LETTERS = list("абвгдеёжҗзийклмнңоөпрстуүфхцчшщъыьэәюя")


# --- Cyrillic -> Latin ------------------------------------------------
# Lossy points are flagged inline.  Multi-char targets (ýo/ýu/ýa/şç) are
# fine: the engine emits them verbatim and case-folds correctly.
CYRILLIC_TO_LATIN = [
    ("а", "a"),
    ("б", "b"),
    ("в", "w"),
    ("г", "g"),
    ("д", "d"),
    ("е", "e"),
    ("ё", "ýo"),
    ("ж", "ž"),
    ("җ", "j"),
    ("з", "z"),
    ("и", "i"),
    ("й", "ý"),
    ("к", "k"),
    ("л", "l"),
    ("м", "m"),
    ("н", "n"),
    ("ң", "ň"),
    ("о", "o"),
    ("ө", "ö"),
    ("п", "p"),
    ("р", "r"),
    ("с", "s"),
    ("т", "t"),
    ("у", "u"),
    ("ү", "ü"),
    ("ф", "f"),
    ("х", "h"),
    ("ц", "s"),  # lossy: loanword-only, often "ts"; collapses with с
    ("ч", "ç"),
    ("ш", "ş"),
    ("щ", "şç"),  # lossy: loanword-only
    ("ъ", ""),  # hard sign — dropped
    ("ы", "y"),
    ("ь", ""),  # soft sign — dropped
    ("э", "e"),  # lossy: collapses with е
    ("ә", "ä"),
    ("ю", "ýu"),
    ("я", "ýa"),
]


# --- Latin -> Cyrillic ------------------------------------------------
# The ý + vowel digraphs MUST be listed; longest-match consumes them
# before the bare "ý" rule.  Order is for readers; engine sorts by
# length.
LATIN_TO_CYRILLIC = [
    ("ýa", "я"),
    ("ýo", "ё"),
    ("ýu", "ю"),
    ("ýe", "е"),  # the iotated /ye/ sound
    ("ý", "й"),
    ("a", "а"),
    ("ä", "ә"),
    ("b", "б"),
    ("ç", "ч"),
    ("d", "д"),
    ("e", "е"),
    ("f", "ф"),
    ("g", "г"),
    ("h", "х"),
    ("i", "и"),
    ("j", "җ"),
    ("ž", "ж"),
    ("k", "к"),
    ("l", "л"),
    ("m", "м"),
    ("n", "н"),
    ("ň", "ң"),
    ("o", "о"),
    ("ö", "ө"),
    ("p", "п"),
    ("r", "р"),
    ("s", "с"),
    ("ş", "ш"),
    ("t", "т"),
    ("u", "у"),
    ("ü", "ү"),
    ("w", "в"),
    ("y", "ы"),
    ("z", "з"),
]


# --- Latin <-> Perso-Arabic (EXPERIMENTAL) ----------------------------
# WARNING: Turkmen Perso-Arabic orthography omits/encodes vowels in
# ways no single static table fully captures, and several Arabic letters
# (e.g. ث/س/ص all ~ "s") collapse on the way back to Latin.  This table
# is a *best-effort* starting point for native-speaker edits — do NOT
# treat its output as authoritative.  Excluded from the round-trip
# guarantees above.
LATIN_TO_ARABIC = [
    ("ç", "چ"),
    ("ž", "ژ"),
    ("ň", "ڭ"),
    ("ä", "أ"),
    ("ö", "ۆ"),
    ("ü", "ۈ"),
    ("ý", "ی"),
    ("a", "ا"),
    ("b", "ب"),
    ("d", "د"),
    ("e", "ە"),
    ("f", "ف"),
    ("g", "گ"),
    ("h", "ھ"),
    ("i", "ی"),
    ("j", "ج"),
    ("k", "ك"),
    ("l", "ل"),
    ("m", "م"),
    ("n", "ن"),
    ("o", "و"),
    ("p", "پ"),
    ("r", "ر"),
    ("s", "س"),
    ("ş", "ش"),
    ("t", "ت"),
    ("u", "ۇ"),
    ("w", "و"),
    ("y", "ی"),
    ("z", "ز"),
]

# Reverse: each Arabic letter -> most likely Latin value (lossy).
ARABIC_TO_LATIN = [
    ("چ", "ç"),
    ("ژ", "ž"),
    ("ڭ", "ň"),
    ("أ", "ä"),
    ("ۆ", "ö"),
    ("ۈ", "ü"),
    ("ا", "a"),
    ("آ", "a"),
    ("ب", "b"),
    ("پ", "p"),
    ("ت", "t"),
    ("ث", "s"),
    ("ج", "j"),
    ("ح", "h"),
    ("خ", "h"),
    ("د", "d"),
    ("ذ", "z"),
    ("ر", "r"),
    ("ز", "z"),
    ("س", "s"),
    ("ش", "ş"),
    ("ص", "s"),
    ("ض", "z"),
    ("ط", "t"),
    ("ظ", "z"),
    ("غ", "g"),
    ("ف", "f"),
    ("ق", "k"),
    ("ك", "k"),
    ("گ", "g"),
    ("ل", "l"),
    ("م", "m"),
    ("ن", "n"),
    ("ھ", "h"),
    ("ه", "h"),
    ("ە", "e"),
    ("و", "o"),
    ("ۇ", "u"),
    ("ی", "y"),
    ("ئ", "y"),
]


# --- Exception dictionary ---------------------------------------------
# Whole-token or multi-word phrase overrides applied before rule
# scanning, for loanwords, frozen historical spellings, and proper
# names the rules would otherwise mangle. Keys are lowercased tokens
# or phrases; whitespace is matched flexibly and the longest phrase
# wins. Extend freely — this is exactly where domain knowledge lives.
CYRILLIC_TO_LATIN_EXCEPTIONS: dict[str, str] = {
    # e.g. "тонна": "tonna",  # add real cases as they are confirmed
}

LATIN_TO_CYRILLIC_EXCEPTIONS: dict[str, str] = {
    # e.g. "tonna": "тонна",
}
