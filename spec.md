# logsum — CLI Specification

## 1. Group key

Rows are grouped by the tuple `(level, service, message)`.
The `timestamp` column is **not** part of the key; it contributes only to
`first_seen` and `last_seen`.

## 2. Normalisation rules

Applied before grouping:

| Field     | Rule                                              |
|-----------|---------------------------------------------------|
| `level`   | Strip whitespace, then uppercase (`error` → `ERROR`) |
| `service` | Strip leading/trailing whitespace; case-sensitive |
| `message` | Strip leading/trailing whitespace; case-sensitive |

No other transformation is applied. Two rows that differ only in internal
whitespace or `level` casing are collapsed into the same group.

## 3. Output columns

`summary.csv` contains exactly these columns in this order:

```
level, service, message, count, first_seen, last_seen
```

- `count` — number of input rows that map to this group (integer ≥ 1).
- `first_seen` — `timestamp` value of the earliest row in the group
  (original string, not parsed).
- `last_seen` — `timestamp` value of the latest row in the group
  (original string, not parsed). Equal to `first_seen` when `count` is 1.

Rows in `summary.csv` are ordered by `first_seen` ascending (lexicographic,
matching ISO-8601 sort order), then by `service` ascending as a tiebreaker.

## 4. Missing level behaviour

A blank `level` field (empty string after stripping) is treated as a valid
group-key component with value `""`. The row is **not** skipped. Blank-level
rows group together normally.

## 5. Malformed timestamp behaviour

If a `timestamp` value cannot be interpreted as an ISO-8601 datetime:

- The raw string is kept as-is for `first_seen`/`last_seen` comparisons
  (lexicographic ordering still applies).
- A warning is emitted to **stderr**: `warning: malformed timestamp on row N: "<value>"`.
- Processing continues; the row is **not** skipped.

The tool does **not** abort on malformed timestamps.

## 6. Empty input behaviour

"Empty" means either:

- The file contains only a header row, or
- The file contains zero rows (including no header).

In both cases the tool writes a header-only `summary.csv` and exits with
code **0**. No warning is emitted.

## 7. CLI flags and exit codes

```
logsum [OPTIONS]

Options:
  -i, --input  PATH   Input CSV file  [default: events.csv]
  -o, --output PATH   Output CSV file [default: summary.csv]
  -h, --help          Show this message and exit
```

| Exit code | Meaning                                        |
|-----------|------------------------------------------------|
| 0         | Success (output written, even if empty)        |
| 1         | Input file not found or not readable           |
| 2         | Input CSV is missing one or more required columns (`timestamp`, `level`, `service`, `message`) |

Errors are written to **stderr** before exiting.

## 8. Explicit out-of-scope items

The following are **not** supported and should not be added without a new
spec revision:

- Filtering by date range or log level.
- Severity ordering of `level` values.
- Output formats other than CSV (JSON, TSV, etc.).
- Streaming or chunked processing for large files.
- Deduplication of rows within a group by timestamp.
- Multi-file input or glob patterns.
- Colour / formatted terminal output.

## Implementation notes

`first_seen` / `last_seen` ordering uses plain string comparison, not datetime
parsing. This works because ISO-8601 timestamps sort lexicographically — but it
means a malformed timestamp (e.g. `not-a-date`) silently wins or loses the
comparison rather than being excluded. The spec accepts this trade-off: warn on
stderr, never abort.

## Signed off Tomasz Ratajczak, 2026-08-22