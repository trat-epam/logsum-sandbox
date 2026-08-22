# CLAUDE.md — sample rule file (fallback for K 5.W.1)

> Stand-in output of K 5.W.1. Drop this in your repo root as `CLAUDE.md` if you
> joined the series at K 5.W.2 and have no rule file of your own.

## Project context
A tiny CLI that summarises a log export: reads `events.csv` (columns: `timestamp`,
`level`, `service`, `message`) and collapses repeated events into a counted summary
CSV. Single-author hobby project, synthetic logs only, no real data.

## Conventions
Code in `src/`, tests in `tests/`, sample data in `data/`. Python 3.11. No new
top-level files outside these folders.

## Utilities to prefer
Standard library only (`csv`, `argparse`); `ruff` for linting. No `pandas`, no
third-party CSV libraries unless explicitly asked.

## Escalation gates
Stop and ask before any third-party dependency. Never overwrite `spec.md` once
signed off. Synthetic data only.
