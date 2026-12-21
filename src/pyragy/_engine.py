"""Generic, case-preserving, longest-match transliteration engine.

The engine is deliberately data-driven: a :class:`Transliterator` is
nothing but an ordered set of ``(source, target)`` string rules plus an
optional exception dictionary applied at the token level.  This keeps
the linguistic knowledge in plain tables (see :mod:`pyragy.tables`),
so it can be reviewed and corrected by people who know Turkmen better
than any algorithm does.

Why longest-match?  Turkmen Latin uses digraph-like sequences (``ýa``,
``ýo``, ``ýu``) corresponding to single Cyrillic letters (``я``, ``ё``,
``ю``).  Greedy longest-match scanning resolves them cleanly.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping

Rule = tuple[str, str]


def _apply_case(src_seg: str, dst: str, *, all_caps_word: bool = False) -> str:
    """Re-apply the casing of ``src_seg`` onto the replacement ``dst``.

    A single capital source letter (e.g. ``Я``) becomes title-cased
    (``Ýa``), while an all-caps word (e.g. ``ЯШЫЛ``) becomes all-caps
    (``ÝAŞYL``).  ``all_caps_word`` supplies the surrounding word
    context for one-letter sources that expand to several letters.
    """
    if not dst:
        return dst
    alphas = [c for c in src_seg if c.isalpha()]
    if not alphas:
        return dst
    if all_caps_word:
        return dst.upper()
    if all(c.isupper() for c in alphas):
        # One source letter expanding to many -> Title, not SHOUT.
        if len(alphas) == 1:
            return dst[:1].upper() + dst[1:]
        return dst.upper()
    if alphas[0].isupper():
        return dst[:1].upper() + dst[1:]
    return dst


def _in_all_caps_word(text: str, start: int, end: int) -> bool:
    """Return True when the word around ``text[start:end]`` is caps.

    A single-letter word is *not* all-caps: ``Я`` alone title-cases to
    ``Ýa``, whereas ``ЯШЫЛ`` shouts to ``ÝAŞYL``.
    """
    left = start
    while left > 0 and text[left - 1].isalpha():
        left -= 1
    right = end
    n = len(text)
    while right < n and text[right].isalpha():
        right += 1
    letters = [c for c in text[left:right] if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters)


class Transliterator:
    """Apply ordered rules to text; longest source match wins.

    Parameters
    ----------
    rules:
        Iterable of ``(source, target)`` pairs.  Sources match
        case-insensitively; the first rule registered for a given
        (lowercased) source wins, so put specific rules first.
    exceptions:
        Optional whole-token overrides applied *before* rule scanning,
        keyed by the lowercased token.  Use this for loanwords and
        historical spellings that the regular rules would mangle.
    name:
        Human-readable label, used in error messages and ``repr``.
    """

    _TOKEN_RE = re.compile(r"\w+|\W+", re.UNICODE)

    def __init__(
        self,
        rules: Iterable[Rule],
        *,
        exceptions: Mapping[str, str] | None = None,
        name: str = "",
    ) -> None:
        self.name = name
        self._map: dict[str, str] = {}
        self._maxlen = 1
        for src, dst in rules:
            key = src.lower()
            if key in self._map:  # first registration wins
                continue
            self._map[key] = dst
            self._maxlen = max(self._maxlen, len(key))
        self._exceptions = {
            k.lower(): v for k, v in (exceptions or {}).items()
        }

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"Transliterator(name={self.name!r}, rules={len(self._map)})"

    def _convert_segment(self, text: str) -> str:
        out = []
        low = text.lower()
        i, n, maxlen = 0, len(text), self._maxlen
        while i < n:
            match = None
            for length in range(min(maxlen, n - i), 0, -1):
                key = low[i : i + length]
                if key in self._map:
                    match = (length, self._map[key])
                    break
            if match is None:
                out.append(text[i])
                i += 1
                continue
            length, dst = match
            out.append(
                _apply_case(
                    text[i : i + length],
                    dst,
                    all_caps_word=_in_all_caps_word(text, i, i + length),
                )
            )
            i += length
        return "".join(out)

    def convert(self, text: str) -> str:
        """Transliterate ``text`` using the exception dictionary."""
        # Normalize first so decomposed input (e.g. Cyrillic "й" as
        # "и" + combining breve) still matches multi-codepoint rules.
        text = unicodedata.normalize("NFC", text)
        if not self._exceptions:
            return self._convert_segment(text)
        # Split into word / non-word runs for whole-token exceptions.
        pieces = []
        for tok in self._TOKEN_RE.findall(text):
            override = self._exceptions.get(tok.lower())
            if override is not None:
                pieces.append(_apply_case(tok, override))
            else:
                pieces.append(self._convert_segment(tok))
        return "".join(pieces)

    # Convenience alias so a Transliterator is callable.
    __call__ = convert
