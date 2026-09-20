# Exit codes

`sqlitebackup` uses a small exit-code surface so cron and CI wrappers can branch without parsing text.

| Code | Meaning | Typical cause |
| --- | --- | --- |
| 0 | success | backup written, integrity check returned `ok`, retention applied |
| 2 | rejected input or failed check | missing source, `--keep` below 1, SQLite error, integrity result other than `ok` |

## What happens on failure

- The process writes a single line to stderr prefixed with `sqlitebackup:`.
- A failed integrity check removes the new copy and leaves older backups alone.
- No partial backup is kept after a failed check.

## Examples

```sh
python sqlitebackup.py app.db --out backups/ --keep 5
echo $?
```

```text
0
```

```sh
python sqlitebackup.py missing.db --out backups/
echo $?
```

```text
sqlitebackup: source database not found: missing.db
2
```

## Notes

- The JSON summary is printed only on success unless `--quiet` is used.
- Exit code `2` is intentionally the only failure code so wrappers can treat any non-zero value as a hard stop.
- Retention failures are treated as failures because the backup set would otherwise grow without bound.
