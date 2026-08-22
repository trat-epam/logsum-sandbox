"""Tests for logsum CLI — derived from spec.md only, implementation not read."""
import csv
import re
import subprocess
import sys
from pathlib import Path

LOGSUM = [sys.executable, str(Path(__file__).parent.parent / "src" / "logsum.py")]
FIXTURES = Path(__file__).parent / "fixtures"
INPUT_COLS = ["timestamp", "level", "service", "message"]
OUTPUT_COLS = ["level", "service", "message", "count", "first_seen", "last_seen"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_csv(path: Path, rows: list[dict], fieldnames: list[str] = INPUT_COLS) -> Path:
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    return path


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def read_header(path: Path) -> list[str]:
    with path.open(newline="") as fh:
        return next(csv.reader(fh))


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        LOGSUM + list(args),
        capture_output=True,
        text=True,
        check=False,
        cwd=str(cwd) if cwd else None,
    )


# ---------------------------------------------------------------------------
# § 1  Grouping
# ---------------------------------------------------------------------------

class TestGrouping:
    def test_identical_rows_collapsed_into_one(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "web", "message": "started"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "web", "message": "started"},
            {"timestamp": "2024-01-01T00:02:00", "level": "INFO", "service": "web", "message": "started"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert result.returncode == 0
        rows = read_csv(out)
        assert len(rows) == 1
        assert rows[0]["count"] == "3"

    def test_different_level_is_different_group(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "web", "message": "msg"},
            {"timestamp": "2024-01-01T00:01:00", "level": "WARN", "service": "web", "message": "msg"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_different_service_is_different_group(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "web", "message": "msg"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "api", "message": "msg"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_different_message_is_different_group(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "alpha"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "svc", "message": "beta"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_timestamp_not_part_of_key(self, tmp_path):
        """Two rows with the same (level, service, message) but different timestamps → one group."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T08:00:00", "level": "ERROR", "service": "api", "message": "timeout"},
            {"timestamp": "2024-01-02T12:00:00", "level": "ERROR", "service": "api", "message": "timeout"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        rows = read_csv(out)
        assert len(rows) == 1
        assert rows[0]["count"] == "2"

    def test_basic_fixture_collapses_to_two_groups(self, tmp_path):
        out = tmp_path / "s.csv"
        run("-i", str(FIXTURES / "basic.csv"), "-o", str(out))
        rows = read_csv(out)
        assert len(rows) == 2


# ---------------------------------------------------------------------------
# § 2  Normalisation
# ---------------------------------------------------------------------------

class TestNormalisation:
    def test_level_lowercase_uppercased(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "error", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["level"] == "ERROR"

    def test_level_mixed_case_uppercased(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "Warning", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["level"] == "WARNING"

    def test_level_whitespace_stripped_then_uppercased(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "  error  ", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["level"] == "ERROR"

    def test_level_casing_rows_collapse_into_one_group(self, tmp_path):
        """'error' and 'ERROR' normalise to the same key."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "error", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T00:01:00", "level": "ERROR", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        rows = read_csv(out)
        assert len(rows) == 1
        assert rows[0]["count"] == "2"

    def test_service_whitespace_stripped(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "  web  ", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["service"] == "web"

    def test_service_is_case_sensitive(self, tmp_path):
        """'Web' and 'web' are distinct services."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "Web", "message": "m"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "web", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_message_whitespace_stripped(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "  hello  "},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["message"] == "hello"

    def test_message_is_case_sensitive(self, tmp_path):
        """'Error' and 'error' messages are distinct keys."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "Error"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "svc", "message": "error"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_outer_whitespace_only_diff_collapses(self, tmp_path):
        """Rows differing only in surrounding service/message whitespace → same group."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "msg"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": " svc", "message": "msg "},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        rows = read_csv(out)
        assert len(rows) == 1
        assert rows[0]["count"] == "2"


# ---------------------------------------------------------------------------
# § 3  Output columns and ordering
# ---------------------------------------------------------------------------

class TestOutputFormat:
    def test_output_header_exact_columns_and_order(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_header(out) == OUTPUT_COLS

    def test_count_reflects_input_rows(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["count"] == "2"

    def test_first_seen_is_lexicographically_earliest_timestamp(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T10:00:00", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T08:00:00", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T09:00:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["first_seen"] == "2024-01-01T08:00:00"

    def test_last_seen_is_lexicographically_latest_timestamp(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T08:00:00", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T10:00:00", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T09:00:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["last_seen"] == "2024-01-01T10:00:00"

    def test_first_seen_equals_last_seen_when_count_one(self, tmp_path):
        ts = "2024-01-15T12:34:56"
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": ts, "level": "DEBUG", "service": "svc", "message": "single"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        row = read_csv(out)[0]
        assert row["first_seen"] == row["last_seen"] == ts

    def test_timestamp_stored_as_original_string_not_reformatted(self, tmp_path):
        ts = "2024-01-01T08:00:00Z"
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": ts, "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        row = read_csv(out)[0]
        assert row["first_seen"] == ts
        assert row["last_seen"] == ts

    def test_output_rows_ordered_by_first_seen_ascending(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-03T00:00:00", "level": "INFO", "service": "a", "message": "z"},
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "b", "message": "y"},
            {"timestamp": "2024-01-02T00:00:00", "level": "INFO", "service": "c", "message": "x"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        first_seens = [r["first_seen"] for r in read_csv(out)]
        assert first_seens == sorted(first_seens)

    def test_output_tiebreaker_on_first_seen_is_service_ascending(self, tmp_path):
        ts = "2024-01-01T00:00:00"
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": ts, "level": "INFO", "service": "zebra", "message": "x"},
            {"timestamp": ts, "level": "INFO", "service": "alpha", "message": "y"},
            {"timestamp": ts, "level": "INFO", "service": "mango", "message": "z"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        services = [r["service"] for r in read_csv(out)]
        assert services == ["alpha", "mango", "zebra"]


# ---------------------------------------------------------------------------
# § 4  Missing level
# ---------------------------------------------------------------------------

class TestMissingLevel:
    def test_blank_level_row_not_skipped(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert result.returncode == 0
        assert len(read_csv(out)) == 1

    def test_blank_level_stored_as_empty_string(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out)[0]["level"] == ""

    def test_blank_level_rows_group_together(self, tmp_path):
        """Empty string and whitespace-only level both normalise to '' and share a group."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T00:01:00", "level": "   ", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        rows = read_csv(out)
        assert len(rows) == 1
        assert rows[0]["count"] == "2"

    def test_blank_level_is_distinct_from_named_level(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T00:01:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert len(read_csv(out)) == 2

    def test_blank_level_no_warning_emitted(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert "warning" not in result.stderr.lower()


# ---------------------------------------------------------------------------
# § 5  Malformed timestamp
# ---------------------------------------------------------------------------

class TestMalformedTimestamp:
    def test_malformed_row_not_skipped(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "not-a-date", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert result.returncode == 0
        assert len(read_csv(out)) == 1

    def test_warning_emitted_to_stderr(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "not-a-date", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert "warning" in result.stderr.lower()

    def test_warning_includes_malformed_value(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "not-a-date", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert "not-a-date" in result.stderr

    def test_warning_format_matches_spec(self, tmp_path):
        """Warning must match: warning: malformed timestamp on row N: "<value>" """
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "not-a-date", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert re.search(r'warning: malformed timestamp on row \d+: "not-a-date"', result.stderr)

    def test_warning_includes_correct_row_number(self, tmp_path):
        """Malformed timestamp on second data row → row number > 1 in warning."""
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "ok"},
            {"timestamp": "bad-ts", "level": "INFO", "service": "svc", "message": "bad"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        m = re.search(r'row (\d+)', result.stderr)
        assert m and int(m.group(1)) > 1

    def test_malformed_timestamp_stored_as_raw_string(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "not-a-date", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        row = read_csv(out)[0]
        assert row["first_seen"] == "not-a-date"
        assert row["last_seen"] == "not-a-date"

    def test_tool_continues_after_malformed_timestamp(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "bad", "level": "INFO", "service": "svc", "message": "m"},
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "other", "message": "ok"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert result.returncode == 0
        assert len(read_csv(out)) == 2

    def test_no_warning_for_valid_timestamps(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "svc", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert "warning" not in result.stderr.lower()

    def test_malformed_ts_fixture_produces_warning_and_two_groups(self, tmp_path):
        out = tmp_path / "s.csv"
        result = run("-i", str(FIXTURES / "with_malformed_ts.csv"), "-o", str(out))
        assert result.returncode == 0
        assert "warning" in result.stderr.lower()
        assert len(read_csv(out)) == 3  # all 3 rows kept, each unique key


# ---------------------------------------------------------------------------
# § 6  Empty input
# ---------------------------------------------------------------------------

class TestEmptyInput:
    def test_header_only_exits_zero(self, tmp_path):
        out = tmp_path / "s.csv"
        result = run("-i", str(FIXTURES / "header_only.csv"), "-o", str(out))
        assert result.returncode == 0

    def test_header_only_output_has_correct_header(self, tmp_path):
        out = tmp_path / "s.csv"
        run("-i", str(FIXTURES / "header_only.csv"), "-o", str(out))
        assert read_header(out) == OUTPUT_COLS

    def test_header_only_output_has_no_data_rows(self, tmp_path):
        out = tmp_path / "s.csv"
        run("-i", str(FIXTURES / "header_only.csv"), "-o", str(out))
        assert read_csv(out) == []

    def test_empty_file_exits_zero(self, tmp_path):
        inp = tmp_path / "empty.csv"
        inp.write_text("")
        out = tmp_path / "s.csv"
        result = run("-i", str(inp), "-o", str(out))
        assert result.returncode == 0

    def test_empty_file_output_has_correct_header(self, tmp_path):
        inp = tmp_path / "empty.csv"
        inp.write_text("")
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_header(out) == OUTPUT_COLS

    def test_empty_file_output_has_no_data_rows(self, tmp_path):
        inp = tmp_path / "empty.csv"
        inp.write_text("")
        out = tmp_path / "s.csv"
        run("-i", str(inp), "-o", str(out))
        assert read_csv(out) == []

    def test_empty_input_no_warning(self, tmp_path):
        out = tmp_path / "s.csv"
        result = run("-i", str(FIXTURES / "header_only.csv"), "-o", str(out))
        assert result.stderr == ""


# ---------------------------------------------------------------------------
# § 7  CLI flags and exit codes
# ---------------------------------------------------------------------------

class TestCLIFlags:
    def test_help_short_flag(self):
        assert run("-h").returncode == 0

    def test_help_long_flag(self):
        assert run("--help").returncode == 0

    def test_short_input_flag(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "s", "message": "m"},
        ])
        out = tmp_path / "out.csv"
        assert run("-i", str(inp), "-o", str(out)).returncode == 0

    def test_long_input_flag(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "s", "message": "m"},
        ])
        out = tmp_path / "out.csv"
        assert run("--input", str(inp), "--output", str(out)).returncode == 0

    def test_default_input_reads_events_csv(self, tmp_path):
        write_csv(tmp_path / "events.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "s", "message": "m"},
        ])
        result = subprocess.run(LOGSUM, capture_output=True, text=True, check=False, cwd=str(tmp_path))
        assert result.returncode == 0

    def test_default_output_writes_summary_csv(self, tmp_path):
        write_csv(tmp_path / "events.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "s", "message": "m"},
        ])
        subprocess.run(LOGSUM, capture_output=True, text=True, check=False, cwd=str(tmp_path))
        assert (tmp_path / "summary.csv").exists()

    def test_exit_code_0_on_success(self, tmp_path):
        inp = write_csv(tmp_path / "e.csv", [
            {"timestamp": "2024-01-01T00:00:00", "level": "INFO", "service": "s", "message": "m"},
        ])
        out = tmp_path / "s.csv"
        assert run("-i", str(inp), "-o", str(out)).returncode == 0

    def test_exit_code_1_file_not_found(self, tmp_path):
        result = run("-i", str(tmp_path / "ghost.csv"), "-o", str(tmp_path / "s.csv"))
        assert result.returncode == 1

    def test_exit_code_1_writes_error_to_stderr(self, tmp_path):
        result = run("-i", str(tmp_path / "ghost.csv"), "-o", str(tmp_path / "s.csv"))
        assert result.stderr.strip() != ""

    def test_exit_code_2_missing_message_column(self, tmp_path):
        inp = tmp_path / "e.csv"
        inp.write_text("timestamp,level,service\n2024-01-01T00:00:00,INFO,svc\n")
        result = run("-i", str(inp), "-o", str(tmp_path / "s.csv"))
        assert result.returncode == 2

    def test_exit_code_2_missing_timestamp_column(self, tmp_path):
        inp = tmp_path / "e.csv"
        inp.write_text("level,service,message\nINFO,svc,msg\n")
        result = run("-i", str(inp), "-o", str(tmp_path / "s.csv"))
        assert result.returncode == 2

    def test_exit_code_2_missing_multiple_columns(self, tmp_path):
        inp = tmp_path / "e.csv"
        inp.write_text("timestamp,level\n2024-01-01,INFO\n")
        result = run("-i", str(inp), "-o", str(tmp_path / "s.csv"))
        assert result.returncode == 2

    def test_exit_code_2_writes_error_to_stderr(self, tmp_path):
        inp = tmp_path / "e.csv"
        inp.write_text("timestamp,level,service\n2024-01-01,INFO,svc\n")
        result = run("-i", str(inp), "-o", str(tmp_path / "s.csv"))
        assert result.returncode == 2
        assert result.stderr.strip() != ""