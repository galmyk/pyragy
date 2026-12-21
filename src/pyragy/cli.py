"""Command-line interface for pyragy.

Examples::

    pyragy convert --to latin "Салам, дүнйә"
    pyragy convert --from latin --to cyrillic "Salam"
    pyragy detect "Салам"
    pyragy fold "Şäher"
    echo "Aşgabat\\nMary\\nBalkan" | pyragy search ashgabat
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

# Allow running this file directly (``python src/pyragy/cli.py``) and
# through the installed entry point or ``python -m pyragy``.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "pyragy"

from . import __version__
from .fuzzy import search as fuzzy_search
from .normalize import fold
from .transliterate import (
    ARABIC,
    CYRILLIC,
    LATIN,
    ScriptCode,
    convert,
    detect_script,
)

# Accept friendly aliases for script names on the CLI.
_SCRIPT_ALIASES: dict[str, ScriptCode] = {
    "latin": LATIN,
    "latn": LATIN,
    "lat": LATIN,
    "cyrillic": CYRILLIC,
    "cyrl": CYRILLIC,
    "cyr": CYRILLIC,
    "arabic": ARABIC,
    "arab": ARABIC,
    "ar": ARABIC,
}


def _parse_script(name: str) -> ScriptCode:
    key = name.lower()
    if key not in _SCRIPT_ALIASES:
        raise argparse.ArgumentTypeError(
            f"unknown script: {name!r} (use latin/cyrillic/arabic)"
        )
    return _SCRIPT_ALIASES[key]


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid int value: {value!r}"
        ) from None
    if number < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return number


def _score(value: str) -> float:
    try:
        score = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid float value: {value!r}"
        ) from None
    if not math.isfinite(score) or not 0.0 <= score <= 1.0:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return score


class _InputError(Exception):
    pass


@contextmanager
def _open_text(path: Path) -> Iterator[TextIO]:
    try:
        with path.open(encoding="utf-8") as handle:
            yield handle
    except OSError as exc:
        raise _InputError(
            f"can't open {str(path)!r}: {exc.strerror}"
        ) from None


def _read_file(path: Path) -> str:
    with _open_text(path) as handle:
        return handle.read()


def _iter_lines(values: list[str], file: Path | None = None) -> Iterator[str]:
    if values:
        yield from " ".join(values).splitlines()
        return
    if file is not None:
        with _open_text(file) as handle:
            for line in handle:
                yield line.rstrip("\r\n")
        return
    for line in sys.stdin:
        yield line.rstrip("\r\n")


def _iter_nonempty_lines(path: Path) -> Iterator[str]:
    for line in _iter_lines([], path):
        stripped = line.strip()
        if stripped:
            yield stripped


def _read_text(values: list[str], file: Path | None = None) -> str:
    """Use positional args if given, otherwise a file or stdin."""
    if values:
        return " ".join(values)
    text = _read_file(file) if file is not None else sys.stdin.read()
    # Strip trailing newlines; print() adds one back.
    return text.rstrip("\r\n")


def _emit(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _cmd_convert(args: argparse.Namespace) -> int:
    source: ScriptCode | None = args.from_script
    target: ScriptCode = args.to_script
    if args.lines:
        lines = _iter_lines(args.text, args.file)
        if args.json:
            output = [
                convert(line, source=source, target=target) for line in lines
            ]
            _emit({"lines": output})
        else:
            for line in lines:
                print(convert(line, source=source, target=target))
        return 0
    text = _read_text(args.text, args.file)
    out = convert(text, source=source, target=target)
    if args.json:
        _emit({"text": out})
    else:
        print(out)
    return 0


def _cmd_detect(args: argparse.Namespace) -> int:
    script = detect_script(_read_text(args.text, args.file))
    if args.json:
        _emit({"script": script})
    else:
        print(script)
    return 0


def _cmd_fold(args: argparse.Namespace) -> int:
    folded = fold(_read_text(args.text, args.file))
    if args.json:
        _emit({"folded": folded})
    else:
        print(folded)
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    if args.file is not None:
        candidates = _iter_nonempty_lines(args.file)
    elif args.candidates:
        candidates = args.candidates
    else:
        candidates = (line.strip() for line in sys.stdin if line.strip())
    hits = fuzzy_search(
        args.query,
        candidates,
        limit=args.limit,
        max_distance=args.max_distance,
        min_score=args.min_score,
    )
    if args.json:
        _emit([asdict(hit) for hit in hits])
    else:
        for hit in hits:
            print(f"{hit.score:.3f}\t{hit.distance}\t{hit.candidate}")
    return 0 if hits else 1


def _add_input_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--file",
        type=Path,
        metavar="PATH",
        help="read input from a file instead of text or stdin",
    )
    parser.add_argument("--json", action="store_true", help="output JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pyragy",
        description="Turkmen writing-system conversion and fuzzy search.",
    )
    parser.add_argument(
        "--version", action="version", version=f"pyragy {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_conv = sub.add_parser("convert", help="transliterate between scripts")
    p_conv.add_argument(
        "--from",
        dest="from_script",
        metavar="SCRIPT",
        type=_parse_script,
        help="source script (auto-detected if omitted)",
    )
    p_conv.add_argument(
        "--to",
        dest="to_script",
        metavar="SCRIPT",
        type=_parse_script,
        default=LATIN,
        help="target script (default: latin)",
    )
    p_conv.add_argument(
        "--lines",
        action="store_true",
        help="process input one line at a time",
    )
    _add_input_options(p_conv)
    p_conv.add_argument("text", nargs="*", help="text (or read from stdin)")
    p_conv.set_defaults(func=_cmd_convert)

    p_det = sub.add_parser("detect", help="detect the script of some text")
    _add_input_options(p_det)
    p_det.add_argument("text", nargs="*", help="text (or read from stdin)")
    p_det.set_defaults(func=_cmd_detect)

    p_fold = sub.add_parser("fold", help="show the canonical fuzzy-search key")
    _add_input_options(p_fold)
    p_fold.add_argument(
        "text", nargs="*", help="text to fold (or read from stdin)"
    )
    p_fold.set_defaults(func=_cmd_fold)

    p_search = sub.add_parser("search", help="cross-script fuzzy search")
    p_search.add_argument("query", help="query text")
    p_search.add_argument(
        "candidates", nargs="*", help="candidates (or one per line on stdin)"
    )
    p_search.add_argument(
        "--file",
        type=Path,
        metavar="PATH",
        help="read candidates one per line from a file",
    )
    p_search.add_argument("--json", action="store_true", help="output JSON")
    p_search.add_argument(
        "--limit",
        type=_non_negative_int,
        default=10,
        help="maximum number of matches to return (default: 10)",
    )
    p_search.add_argument(
        "--max-distance",
        type=_non_negative_int,
        default=None,
        help="maximum folded edit distance",
    )
    p_search.add_argument(
        "--min-score",
        "--threshold",
        dest="min_score",
        type=_score,
        default=0.0,
        help="minimum similarity score (alias: --threshold)",
    )
    p_search.set_defaults(func=_cmd_search)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "file", None) is not None:
        values = (
            args.candidates
            if args.command == "search"
            else getattr(args, "text", None)
        )
        if values:
            parser.error("--file cannot be combined with positional input")
    try:
        result: int = args.func(args)
    except _InputError as exc:
        parser.error(str(exc))
    return result


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
