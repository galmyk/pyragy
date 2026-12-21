"""Generic, case-preserving, longest-match transliteration engine.

The engine is deliberately data-driven: a :class:`Transliterator` is
nothing but an ordered set of ``(source, target)`` string rules plus an
optional exception dictionary applied at the token and phrase level.
This keeps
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


class _TrieNode:
    __slots__ = ("children", "target")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.target: str | None = None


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


def _all_caps_word_flags(text: str) -> list[bool]:
    """Mark characters belonging to all-caps words (2+ letters).

    A single-letter word is *not* all-caps: ``Я`` alone title-cases to
    ``Ýa``, whereas ``ЯШЫЛ`` shouts to ``ÝAŞYL``.
    """
    flags = [False] * len(text)
    i, n = 0, len(text)
    while i < n:
        if not text[i].isalpha():
            i += 1
            continue
        start = i
        all_caps = True
        while i < n and text[i].isalpha():
            if not text[i].isupper():
                all_caps = False
            i += 1
        if i - start >= 2 and all_caps:
            flags[start:i] = [True] * (i - start)
    return flags


class Transliterator:
    """Apply ordered rules to text; longest source match wins.

    Parameters
    ----------
    rules:
        Iterable of ``(source, target)`` pairs.  Sources match
        case-insensitively; the first rule registered for a given
        (lowercased) source wins, so put specific rules first.
    exceptions:
        Optional whole-token or multi-word phrase overrides applied
        *before* rule scanning, keyed by the lowercased token or phrase.
        Whitespace between phrase words is matched flexibly, and the
        longest matching phrase wins.  Use this for loanwords,
        historical spellings, and proper names that the regular rules
        would mangle.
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
        self._trie = _TrieNode()
        self._rule_count = 0
        self._maxlen = 1
        for src, dst in rules:
            normalized = unicodedata.normalize("NFC", src)
            key = normalized.lower()
            self._maxlen = max(self._maxlen, len(normalized))
            node = self._trie
            for ch in key:
                child = node.children.get(ch)
                if child is None:
                    child = _TrieNode()
                    node.children[ch] = child
                node = child
            if node.target is not None:  # first registration wins
                continue
            node.target = dst
            self._rule_count += 1
        self._exceptions: dict[tuple[str, ...], str] = {}
        for key, value in (exceptions or {}).items():
            normalized = unicodedata.normalize("NFC", key)
            tokens = tuple(
                self._normalize_token(tok)
                for tok in self._TOKEN_RE.findall(normalized)
            )
            if tokens:
                self._exceptions[tokens] = value
        self._max_exception_tokens = max(
            (len(key) for key in self._exceptions), default=0
        )

    @staticmethod
    def _normalize_token(token: str) -> str:
        return " " if token.isspace() else token.lower()

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"Transliterator(name={self.name!r}, rules={self._rule_count})"

    def _convert_segment(self, text: str) -> str:
        out = []
        # Lower per character so length-changing mappings (e.g. İ) do
        # not shift the indices used to slice the original text.
        folded = [ch.lower() for ch in text]
        all_caps = _all_caps_word_flags(text)
        i, n, maxlen = 0, len(text), self._maxlen
        while i < n:
            node = self._trie
            match_length = 0
            match_dst: str | None = None
            limit = min(n, i + maxlen)
            for j in range(i, limit):
                dead = False
                for ch in folded[j]:
                    next_node = node.children.get(ch)
                    if next_node is None:
                        dead = True
                        break
                    node = next_node
                if dead:
                    break
                if node.target is not None:
                    match_length = j - i + 1
                    match_dst = node.target
            if match_dst is None:
                out.append(text[i])
                i += 1
                continue
            out.append(
                _apply_case(
                    text[i : i + match_length],
                    match_dst,
                    all_caps_word=all_caps[i],
                )
            )
            i += match_length
        return "".join(out)

    def convert(self, text: str) -> str:
        """Transliterate ``text`` using the exception dictionary."""
        # Normalize first so decomposed input (e.g. Cyrillic "й" as
        # "и" + combining breve) still matches multi-codepoint rules.
        text = unicodedata.normalize("NFC", text)
        if not self._exceptions:
            return self._convert_segment(text)
        # Split into word/non-word runs for token and phrase exceptions.
        tokens = self._TOKEN_RE.findall(text)
        normalized = [self._normalize_token(tok) for tok in tokens]
        pieces: list[str] = []
        i, n = 0, len(tokens)
        while i < n:
            max_length = min(self._max_exception_tokens, n - i)
            match: tuple[int, str] | None = None
            for length in range(max_length, 0, -1):
                key = tuple(normalized[i : i + length])
                override = self._exceptions.get(key)
                if override is not None:
                    match = (length, override)
                    break
            if match is not None:
                length, override = match
                span = "".join(tokens[i : i + length])
                pieces.append(_apply_case(span, override))
                i += length
            else:
                pieces.append(self._convert_segment(tokens[i]))
                i += 1
        return "".join(pieces)

    # Convenience alias so a Transliterator is callable.
    __call__ = convert
