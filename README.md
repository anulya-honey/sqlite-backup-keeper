# sqlite-backup-keeper

Copy a live SQLite database without stopping writers, verify the copy, and keep a small rotation on disk.

## Quick start

```sh
git clone https://github.com/anulya-honey/sqlite-backup-keeper
cd sqlite-backup-keeper
python sqlitebackup.py app.db --out backups/ --keep 5
```

Sample output:

```json
{"backup": "backups/app-20250101T120000123456Z.db", "bytes": 24576, "integrity": "ok", "removed": [], "source": "app.db"}
```

## What it does

- Opens the source in read-only URI mode.
- Uses SQLite's online backup API to copy pages into a new file.
- Runs `PRAGMA integrity_check` on the finished copy.
- Deletes the copy and exits non-zero if the check fails.
- Prunes older backups by filename, keeping the newest `--keep` files.

The source database can be busy. The backup is a consistent snapshot as of the moment the copy starts.

## Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `database` | required | Path to the source SQLite database |
| `--out` | `backups` | Directory for generated copies |
| `--keep` | `5` | Number of backup files to retain |
| `--prefix` | source stem | Filename prefix for generated copies |
| `--quiet` | off | Suppress the JSON summary |

Exit codes:

- `0`: backup written, verified, and retention applied.
- `2`: bad input, missing source, zero retention, or integrity failure.

## How it works

`run_backup` builds a timestamped target name under `--out`, opens the source read-only, and calls `Connection.backup`. After the copy closes, `check_integrity` opens the target read-only and reads the first row from `PRAGMA integrity_check`. Only an `ok` result is accepted. `prune_backups` sorts matching files by name and unlinks everything older than the newest `--keep` entries.

Timestamp names use UTC and microseconds so two runs in the same second do not collide.

## Development

```sh
python -m unittest discover -s tests -v
```

The project uses only the Python standard library. Tests create temporary databases and do not touch the working tree.

## Limitations

- Backup names sort lexicographically; keep the timestamp format intact.
- Retention only removes files that match `<prefix>-*.db` in the output directory.
- A failed integrity check removes the new copy, not older backups.
- No scheduling, compression, or remote storage is included.

## License

MIT. See `LICENSE`.
