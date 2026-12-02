from datetime import date

from energy_tracker.cli import main
from energy_tracker.store import save_series


def test_list_includes_brent(capsys):
    assert main(["list"]) == 0
    output = capsys.readouterr().out
    assert "brent" in output
    assert "BZ=F" in output


def test_unknown_series_does_not_fetch(tmp_path, capsys):
    code = main(["fetch", "--only", "not-a-series", "--data-dir", str(tmp_path)])
    captured = capsys.readouterr()
    assert code == 2
    assert "Unknown series" in captured.err
    assert list(tmp_path.glob("series/*.csv")) == []


def test_summary_command_prints_the_briefing(tmp_path, capsys):
    save_series(
        tmp_path,
        "brent",
        [
            (date(2026, 11, 1), 100),
            (date(2026, 11, 2), 100),
            (date(2026, 11, 3), 100),
            (date(2026, 11, 4), 100),
            (date(2026, 11, 5), 101),
            (date(2026, 11, 6), 102.1),
        ],
        date(2024, 1, 1),
    )
    assert main(["summary", "--data-dir", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert output.startswith("Brent up 2.1% this week\n")
    assert "As of 2026-11-06." in output
