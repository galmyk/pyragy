import io
import subprocess
import sys
from pathlib import Path

import pytest

from pyragy.cli import main


def _stdin(monkeypatch, text):
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))


def test_cli_convert_reads_stdin_without_double_newline(monkeypatch, capsys):
    _stdin(monkeypatch, "Салам\n")
    assert main(["convert", "--to", "latin"]) == 0
    assert capsys.readouterr().out == "Salam\n"


def test_cli_convert_positional_and_script_aliases(capsys):
    args = ["convert", "--from", "latin", "--to", "cyrillic", "Salam"]
    assert main(args) == 0
    assert capsys.readouterr().out == "Салам\n"


def test_cli_detect_and_fold(capsys):
    assert main(["detect", "Салам"]) == 0
    assert capsys.readouterr().out == "cyrl\n"
    assert main(["fold", "Şäher"]) == 0
    assert capsys.readouterr().out == "saher\n"


def test_cli_search_candidates_and_stdin(monkeypatch, capsys):
    assert main(["search", "ashgabat", "Ашгабат", "Мары"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "0.875\t1\tАшгабат"

    _stdin(monkeypatch, "Ашгабат\nМары\n")
    assert main(["search", "ashgabat"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "0.875\t1\tАшгабат"


def test_cli_search_no_hits_exits_nonzero(capsys):
    assert main(["search", "zzzz", "Мары", "--max-distance", "1"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_rejects_unknown_script(capsys):
    with pytest.raises(SystemExit):
        main(["convert", "--to", "klingon", "Salam"])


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
def test_cli_rejects_invalid_search_options(capsys, args, message):
    with pytest.raises(SystemExit) as exc:
        main(["search", "a", "a", *args])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert message in err


def test_cli_threshold_alias_for_min_score(capsys):
    assert (
        main(["search", "aşgabat", "aşgabat", "mary", "--threshold", "0.99"])
        == 0
    )
    assert capsys.readouterr().out == "1.000\t0\taşgabat\n"


def test_cli_threshold_alias_is_validated(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["search", "a", "a", "--threshold", "2"])
    assert exc.value.code == 2
    assert "must be between 0 and 1" in capsys.readouterr().err


def test_cli_accepts_boundary_search_options(capsys):
    assert main(["search", "a", "a", "--min-score", "1.0"]) == 0
    assert capsys.readouterr().out == "1.000\t0\ta\n"
    assert main(["search", "a", "b", "--max-distance", "0"]) == 1
    assert capsys.readouterr().out == ""
    assert main(["search", "a", "a", "--limit", "0"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_runs_as_script_and_module():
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
