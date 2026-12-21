import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from pyragy.cli import main


def _stdin(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))


def test_cli_convert_reads_stdin_without_double_newline(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stdin(monkeypatch, "Салам\n")
    assert main(["convert", "--to", "latin"]) == 0
    assert capsys.readouterr().out == "Salam\n"


def test_cli_convert_positional_and_script_aliases(
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = ["convert", "--from", "latin", "--to", "cyrillic", "Salam"]
    assert main(args) == 0
    assert capsys.readouterr().out == "Салам\n"


def test_cli_detect_and_fold(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["detect", "Салам"]) == 0
    assert capsys.readouterr().out == "cyrl\n"
    assert main(["fold", "Şäher"]) == 0
    assert capsys.readouterr().out == "saher\n"


def test_cli_convert_lines_from_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stdin(monkeypatch, "Салам\n\nМары\n")
    assert main(["convert", "--lines"]) == 0
    assert capsys.readouterr().out == "Salam\n\nMary\n"


def test_cli_convert_lines_from_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "words.txt"
    path.write_text("Салам\nМары\n", encoding="utf-8")
    assert main(["convert", "--file", str(path), "--lines"]) == 0
    assert capsys.readouterr().out == "Salam\nMary\n"


def test_cli_convert_file_without_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "text.txt"
    path.write_text("Салам\n", encoding="utf-8")
    assert main(["convert", "--file", str(path)]) == 0
    assert capsys.readouterr().out == "Salam\n"


def test_cli_detect_and_fold_file_and_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "text.txt"
    path.write_text("Салам", encoding="utf-8")
    assert main(["detect", "--file", str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"script": "cyrl"}
    path.write_text("Şäher", encoding="utf-8")
    assert main(["fold", "--file", str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"folded": "saher"}


def test_cli_convert_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["convert", "Салам", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"text": "Salam"}
    assert main(["convert", "--json", "--lines", "Салам Мары"]) == 0
    assert json.loads(capsys.readouterr().out) == {"lines": ["Salam Mary"]}


def test_cli_convert_lines_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stdin(monkeypatch, "Салам\nМары\n")
    assert main(["convert", "--lines", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"lines": ["Salam", "Mary"]}


def test_cli_search_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["search", "ashgabat", "Ашгабат", "Мары", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0] == {
        "candidate": "Ашгабат",
        "score": 0.875,
        "distance": 1,
    }


def test_cli_search_json_no_hits(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["search", "zzzz", "Мары", "--json", "--max-distance", "1"]
    assert main(args) == 1
    assert json.loads(capsys.readouterr().out) == []


def test_cli_search_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "candidates.txt"
    path.write_text("Ашгабат\nМары\n", encoding="utf-8")
    assert main(["search", "ashgabat", "--file", str(path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "0.875\t1\tАшгабат"


def test_cli_rejects_file_with_positional_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "input.txt"
    path.write_text("Салам", encoding="utf-8")
    invocations = [
        ["convert", "text", "--file", str(path)],
        ["detect", "text", "--file", str(path)],
        ["fold", "text", "--file", str(path)],
        ["search", "query", "candidate", "--file", str(path)],
    ]
    for argv in invocations:
        with pytest.raises(SystemExit) as exc:
            main(argv)
        assert exc.value.code == 2
        assert "--file cannot be combined" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["convert", "--file", "{path}"],
        ["convert", "--lines", "--file", "{path}"],
        ["search", "a", "--file", "{path}"],
    ],
)
def test_cli_rejects_missing_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    missing = tmp_path / "missing.txt"
    args = [arg.format(path=missing) for arg in argv]
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "No such file or directory" in capsys.readouterr().err


def test_cli_search_candidates_and_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["search", "ashgabat", "Ашгабат", "Мары"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "0.875\t1\tАшгабат"

    _stdin(monkeypatch, "Ашгабат\nМары\n")
    assert main(["search", "ashgabat"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "0.875\t1\tАшгабат"


def test_cli_search_no_hits_exits_nonzero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["search", "zzzz", "Мары", "--max-distance", "1"]) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "args",
    [
        ["convert", "--to", "klingon", "Salam"],
        ["convert", "--from", "klingon", "Salam"],
    ],
)
def test_cli_rejects_unknown_script(
    capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "unknown script" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args,message",
    [
        (["--limit", "-1"], "must be non-negative"),
        (["--limit", "abc"], "invalid int value"),
        (["--max-distance", "-1"], "must be non-negative"),
        (["--max-distance", "abc"], "invalid int value"),
        (["--min-score", "-0.1"], "must be between 0 and 1"),
        (["--min-score", "1.1"], "must be between 0 and 1"),
        (["--min-score", "nan"], "must be between 0 and 1"),
        (["--min-score", "inf"], "must be between 0 and 1"),
        (["--min-score", "abc"], "invalid float value"),
    ],
)
def test_cli_rejects_invalid_search_options(
    capsys: pytest.CaptureFixture[str], args: list[str], message: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["search", "a", "a", *args])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert message in err


def test_cli_threshold_alias_for_min_score(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        main(["search", "aşgabat", "aşgabat", "mary", "--threshold", "0.99"])
        == 0
    )
    assert capsys.readouterr().out == "1.000\t0\taşgabat\n"


def test_cli_threshold_alias_is_validated(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["search", "a", "a", "--threshold", "2"])
    assert exc.value.code == 2
    assert "must be between 0 and 1" in capsys.readouterr().err


def test_cli_accepts_boundary_search_options(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["search", "a", "a", "--min-score", "1.0"]) == 0
    assert capsys.readouterr().out == "1.000\t0\ta\n"
    assert main(["search", "a", "b", "--max-distance", "0"]) == 1
    assert capsys.readouterr().out == ""
    assert main(["search", "a", "a", "--limit", "0"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_empty_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stdin(monkeypatch, "")
    assert main(["convert"]) == 0
    assert capsys.readouterr().out == "\n"
    _stdin(monkeypatch, "")
    assert main(["detect"]) == 0
    assert capsys.readouterr().out == "unknown\n"
    _stdin(monkeypatch, "")
    assert main(["fold"]) == 0
    assert capsys.readouterr().out == "\n"
    _stdin(monkeypatch, "")
    assert main(["search", "a"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_search_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["search", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "query text" in out
    assert "--max-distance" in out
    assert "maximum folded edit distance" in out


def test_cli_missing_subcommand_and_version(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.startswith("pyragy ")


def test_cli_runs_as_script_and_module() -> None:
    cli = Path(__file__).resolve().parents[1] / "src" / "pyragy" / "cli.py"
    direct = subprocess.run(
        [sys.executable, str(cli), "detect", "Салам"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert direct.stdout == "cyrl\n"
    module = subprocess.run(
        [sys.executable, "-m", "pyragy", "detect", "Салам"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert module.stdout == "cyrl\n"
