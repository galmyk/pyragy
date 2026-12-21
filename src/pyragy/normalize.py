"""Normalization: collapse any Turkmen text to a canonical phonetic key.

``fold`` is the workhorse behind cross-script fuzzy search.  It
first transliterates whatever script it is given into Latin, then
strips the Turkmen diacritics down to a loose ASCII-ish key so that
near-homophones and cross-script spellings collide:

    fold("Şäher")  == fold("шәхер")  == "saher"

This deliberately discards information (ä/a, ö/o, ü/u, ç/c, ş/s ...).
It is the right key for *forgiving search*, not for display.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

from .transliterate import ARABIC, CYRILLIC, to_latin

# Latin -> loose ASCII fold.  Single-char targets keep the key short
# and make soft/hard variants (ş~s, ç~c) collide, as fuzzy search wants.
_FOLD = {
    "ä": "a",
    "ö": "o",
    "ü": "u",
    "ç": "c",
    "ş": "s",
    "ž": "z",
    "ň": "n",
    "ý": "y",
}


FOLD_CACHE_SIZE = 4096


@lru_cache(maxsize=FOLD_CACHE_SIZE)
def fold(text: str) -> str:
    """Return a lowercase, diacritic-free, cross-script search key.

    Results use a bounded LRU cache (``FOLD_CACHE_SIZE`` entries);
    ``cache_info()`` and ``cache_clear()`` are available on this
    function.
    """
    # Convert every non-Latin character, not just the dominant script,
    # so mixed-script input folds consistently.  Both transliterators
    # leave characters outside their source script untouched.
    latin = to_latin(text, source=ARABIC)
    latin = to_latin(latin, source=CYRILLIC)
    latin = unicodedata.normalize("NFC", latin)
    out = []
    for ch in latin.lower():
        if ch in _FOLD:
            out.append(_FOLD[ch])
        elif ch.isalnum():
            out.append(ch)
        elif ch.isspace():
            out.append(" ")
        # everything else (punctuation) is dropped
    return "".join(out)
