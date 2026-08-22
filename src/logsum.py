import argparse
import csv
import sys
from datetime import datetime

REQUIRED_COLUMNS = {"timestamp", "level", "service", "message"}
OUTPUT_COLUMNS = ["level", "service", "message", "count", "first_seen", "last_seen"]


def _is_valid_timestamp(value: str) -> bool:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _normalise(row: dict) -> dict:
    return {
        "level": row["level"].strip().upper(),
        "service": row["service"].strip(),
        "message": row["message"].strip(),
        "timestamp": row["timestamp"],
    }


def summarise(input_path: str, output_path: str) -> None:
    try:
        with open(input_path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)

            if not reader.fieldnames:
                _write_header_only(output_path)
                return

            missing = REQUIRED_COLUMNS - set(reader.fieldnames)
            if missing:
                print(f"error: missing required columns: {', '.join(sorted(missing))}", file=sys.stderr)
                sys.exit(2)

            groups: dict[tuple, dict] = {}

            for row_num, raw in enumerate(reader, start=2):
                ts = raw["timestamp"]
                if not _is_valid_timestamp(ts):
                    print(f'warning: malformed timestamp on row {row_num}: "{ts}"', file=sys.stderr)

                norm = _normalise(raw)
                key = (norm["level"], norm["service"], norm["message"])

                if key not in groups:
                    groups[key] = {"count": 0, "first_seen": ts, "last_seen": ts}

                entry = groups[key]
                entry["count"] += 1
                entry["first_seen"] = min(entry["first_seen"], ts)
                entry["last_seen"] = max(entry["last_seen"], ts)

            _write_summary(output_path, groups)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)


def _write_header_only(path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=OUTPUT_COLUMNS).writeheader()


def _write_summary(path: str, groups: dict) -> None:
    rows = []
    for (level, service, message), data in groups.items():
        rows.append({
            "level": level, "service": service, "message": message,
            "count": data["count"],
            "first_seen": data["first_seen"],
            "last_seen": data["last_seen"],
        })
    rows.sort(key=lambda r: (r["first_seen"], r["service"]))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="logsum",
        description="Collapse repeated log events into a counted summary CSV.",
    )
    parser.add_argument("input_pos",  nargs="?", default=None, metavar="INPUT")
    parser.add_argument("output_pos", nargs="?", default=None, metavar="OUTPUT")
    parser.add_argument("-i", "--input",  default="events.csv", metavar="PATH")
    parser.add_argument("-o", "--output", default="summary.csv", metavar="PATH")
    args = parser.parse_args()
    summarise(args.input_pos or args.input, args.output_pos or args.output)


if __name__ == "__main__":
    main()
