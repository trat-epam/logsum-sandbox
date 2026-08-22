# Test run notes

**Suite:** `tests/test_logsum.py`  
**Result:** 55 passed, 2 failed → after fix: 57 passed, 0 failed

---

## Failure recorded

**Tests:** `TestCLIFlags::test_default_input_reads_events_csv`,
`TestCLIFlags::test_default_output_writes_summary_csv`

### Symptom

Both tests set `cwd=str(tmp_path)` so that the default `events.csv` /
`summary.csv` paths resolve inside the temp directory. Both failed with
exit code 2 and this message on stderr:

```
can't open file '…\tmp_path\src\logsum.py': [Errno 2] No such file or directory
```

### Isolation method

Read the error text directly from `CompletedProcess.stderr` in the
pytest failure output. No extra probing needed — the OS error pinpointed
the problem in one line.

### Decision: **test bug**

`LOGSUM` was defined as `[sys.executable, "src/logsum.py"]` — a relative
path. When `subprocess.run` receives `cwd=tmp_path`, Python resolves
*all* relative paths (including the script argument) against that working
directory, not against the project root. The implementation was never
invoked.

### Fix applied

```python
# before
LOGSUM = [sys.executable, "src/logsum.py"]

# after
LOGSUM = [sys.executable, str(Path(__file__).parent.parent / "src" / "logsum.py")]
```

Using an absolute path derived from `__file__` makes `LOGSUM` invariant
to `cwd` overrides.