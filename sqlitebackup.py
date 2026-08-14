from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

BACKUP_SUFFIX = '.db'
INTEGRITY_OK = 'ok'


@dataclass(frozen=True)
class BackupResult:
    source: str
    backup: str
    integrity: str
    bytes: int
    removed: list[str]


@dataclass(frozen=True)
class RetentionResult:
    kept: list[str]
    removed: list[str]


def backup_name(source: Path, out_dir: Path, prefix: str | None = None) -> Path:
    stem = prefix or source.stem
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    return out_dir / f'{stem}-{stamp}{BACKUP_SUFFIX}'


def connect_readonly(path: Path) -> sqlite3.Connection:
    uri = f'file:{path.resolve().as_posix()}?mode=ro'
    return sqlite3.connect(uri, uri=True)


def check_integrity(path: Path) -> str:
    conn = connect_readonly(path)
    try:
        row = conn.execute('PRAGMA integrity_check').fetchone()
    finally:
        conn.close()
    if row is None:
        return 'missing-result'
    return str(row[0])


def copy_database(source: Path, destination: Path) -> int:
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = connect_readonly(source)
    dst = sqlite3.connect(destination)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    return destination.stat().st_size


def list_backups(out_dir: Path, prefix: str) -> list[Path]:
    if not out_dir.exists():
        return []
    pattern = f'{prefix}-*{BACKUP_SUFFIX}'
    return sorted(out_dir.glob(pattern), key=lambda p: p.name)


def prune_backups(out_dir: Path, prefix: str, keep: int) -> RetentionResult:
    if keep < 1:
        raise ValueError('keep must be at least 1')
    backups = list_backups(out_dir, prefix)
    stale = backups[:-keep] if len(backups) > keep else []
    removed: list[str] = []
    for path in stale:
        path.unlink()
        removed.append(path.name)
    kept = [p.name for p in backups[-keep:]]
    return RetentionResult(kept=kept, removed=removed)


def run_backup(
    source: Path,
    out_dir: Path,
    keep: int,
    prefix: str | None = None,
) -> BackupResult:
    if not source.is_file():
        raise FileNotFoundError(f'source database not found: {source}')
    if keep < 1:
        raise ValueError('keep must be at least 1')
    stem = prefix or source.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    target = backup_name(source, out_dir, stem)
    size = copy_database(source, target)
    integrity = check_integrity(target)
    if integrity != INTEGRITY_OK:
        target.unlink(missing_ok=True)
        raise RuntimeError(f'integrity check failed: {integrity}')
    retention = prune_backups(out_dir, stem, keep)
    return BackupResult(
        source=str(source),
        backup=str(target),
        integrity=integrity,
        bytes=size,
        removed=retention.removed,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='sqlitebackup',
        description='Copy a live SQLite database and keep a bounded backup set.',
    )
    parser.add_argument('database', type=Path, help='path to the source SQLite database')
    parser.add_argument('--out', type=Path, default=Path('backups'), help='backup directory')
    parser.add_argument('--keep', type=int, default=5, help='number of backups to retain')
    parser.add_argument('--prefix', default=None, help='override the backup filename prefix')
    parser.add_argument('--quiet', action='store_true', help='suppress JSON summary output')
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run_backup(args.database, args.out, args.keep, args.prefix)
    except (FileNotFoundError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f'sqlitebackup: {exc}', file=sys.stderr)
        return 2
    if not args.quiet:
        print(json.dumps(asdict(result), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
