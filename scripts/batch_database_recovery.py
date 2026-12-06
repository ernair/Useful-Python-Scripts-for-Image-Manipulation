"""
SQLite Script Vault & Recovery Manager (via Click & sqlite3)
============================================================
Backs up all Python scripts in the 'scripts/' directory into a lightweight 
local SQLite database ('database/scripts_backup.db') and maintains a human-
readable JSON inventory ('config/scripts_manifest.json'). Allows instant 
integrity verification (--status) and one-command restoration (--restore) if 
any tool is accidentally deleted or corrupted.

Prerequisites:
    pip install click

Usage:
    python batch_database_recovery.py [options]

Examples:
    python batch_database_recovery.py --backup
    python batch_database_recovery.py --status
    python batch_database_recovery.py --restore batch_trim.py
    python batch_database_recovery.py --restore missing
"""

import os
import json
import hashlib
import sqlite3
from datetime import datetime
import click

try:
    from paths import SCRIPTS_DIR, CONFIG_DIR, DATABASE_DIR, BACKUP_DB_PATH, MANIFEST_JSON_PATH
except ImportError:
    SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
    PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
    CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
    DATABASE_DIR = os.path.join(PROJECT_ROOT, "database")
    BACKUP_DB_PATH = os.path.join(DATABASE_DIR, "scripts_backup.db")
    MANIFEST_JSON_PATH = os.path.join(CONFIG_DIR, "scripts_manifest.json")

def init_database():
    """Creates the database folder, SQLite file, and required table if missing."""
    os.makedirs(DATABASE_DIR, exist_ok=True)
    os.makedirs(CONFIG_DIR, exist_ok=True)
    
    with sqlite3.connect(BACKUP_DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS script_backups (
                filename TEXT PRIMARY KEY,
                source_code TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.commit()

def compute_sha256(text_content):
    """Computes a clean SHA256 hex digest for UTF-8 source code."""
    return hashlib.sha256(text_content.encode('utf-8')).hexdigest()

def extract_summary(source_code):
    """Extracts the first non-empty summary line from a script's docstring."""
    lines = source_code.splitlines()
    in_doc = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('"""') or stripped.startswith("'''"):
            if not in_doc:
                in_doc = True
                rest = stripped[3:].strip()
                if rest and not rest.startswith('='):
                    return rest
                continue
            else:
                break
        if in_doc and stripped and not stripped.startswith('='):
            return stripped
    return "Python utility script"

def backup_all_scripts():
    """Scans SCRIPTS_DIR, stores all .py files in SQLite, and updates scripts_manifest.json."""
    init_database()
    py_files = tuple(
        sorted(
            f for f in os.listdir(SCRIPTS_DIR)
            if f.lower().endswith('.py')
        )
    )
    if not py_files:
        return 0, 0

    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    manifest_entries = {}
    updated_count = 0

    with sqlite3.connect(BACKUP_DB_PATH) as conn:
        cur = conn.cursor()
        for fname in py_files:
            full_path = os.path.join(SCRIPTS_DIR, fname)
            with open(full_path, 'r', encoding='utf-8') as f:
                code = f.read()

            digest = compute_sha256(code)
            size_b = len(code.encode('utf-8'))
            summary = extract_summary(code)

            cur.execute("SELECT sha256 FROM script_backups WHERE filename = ?", (fname,))
            row = cur.fetchone()
            if row is None or row[0] != digest:
                cur.execute("""
                    INSERT INTO script_backups (filename, source_code, sha256, size_bytes, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(filename) DO UPDATE SET
                        source_code=excluded.source_code,
                        sha256=excluded.sha256,
                        size_bytes=excluded.size_bytes,
                        updated_at=excluded.updated_at
                """, (fname, code, digest, size_b, now_iso))
                updated_count += 1

            manifest_entries[fname] = {
                "description": summary,
                "sha256": digest,
                "size_bytes": size_b,
                "last_backed_up": now_iso
            }
        conn.commit()

    manifest_data = {
        "manifest_updated": now_iso,
        "total_scripts": len(manifest_entries),
        "scripts": manifest_entries
    }
    with open(MANIFEST_JSON_PATH, 'w', encoding='utf-8') as mf:
        json.dump(manifest_data, mf, indent=4)

    return len(py_files), updated_count

# --- CLICK CLI CONFIGURATION ---

@click.command()
@click.option('--backup', 'backup_mode', is_flag=True, help='Back up all scripts from scripts/ into SQLite and update scripts_manifest.json.')
@click.option('--status', 'status_mode', is_flag=True, help='Check scripts/ against the backup database and manifest for missing or modified files.')
@click.option('--restore', 'restore_target', default=None, help="Restore a specific script (e.g., 'batch_trim.py'), 'missing', or 'all'.")
@click.option('-f', '--force', is_flag=True, help='Overwrite existing files on disk without asking when using --restore.')
def manage_recovery(backup_mode, status_mode, restore_target, force):
    """SQLite Script Vault & Disaster Recovery Tool.
    
    Protects your toolkit by storing versioned snapshots of every script in 
    'database/scripts_backup.db' and tracking them in 'config/scripts_manifest.json'.
    """
    if not backup_mode and not status_mode and not restore_target:
        click.secho("Error: Choose an action: --backup, --status, or --restore <filename|missing|all>.", fg='red', bold=True)
        return

    # --- MODE 1: BACKUP / SYNC ---
    if backup_mode:
        total, changed = backup_all_scripts()
        click.secho(f"\nBackup complete! Synced {total} script(s) ({changed} new/updated) into SQLite vault.", fg='green', bold=True)
        click.echo(f"  Database : {BACKUP_DB_PATH}")
        click.echo(f"  Manifest : {MANIFEST_JSON_PATH}\n")
        return

    if not os.path.exists(BACKUP_DB_PATH):
        click.secho("No backup database found yet. Run '--backup' first to initialize the vault.", fg='yellow', bold=True)
        return

    # --- MODE 2: STATUS CHECK ---
    if status_mode:
        click.secho("\n--- Script Vault Integrity Status ---", fg='cyan', bold=True)
        with sqlite3.connect(BACKUP_DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT filename, sha256, size_bytes, updated_at FROM script_backups ORDER BY filename")
            records = cur.fetchall()

        if not records:
            click.secho("Database is empty. Run '--backup' to store your scripts.", fg='yellow')
            return

        missing_count = 0
        modified_count = 0
        ok_count = 0

        for fname, db_hash, db_size, updated_at in records:
            disk_path = os.path.join(SCRIPTS_DIR, fname)
            if not os.path.exists(disk_path):
                click.secho(f"  [MISSING]  {fname:<30} (Backed up: {updated_at})", fg='red', bold=True)
                missing_count += 1
            else:
                with open(disk_path, 'r', encoding='utf-8') as f:
                    disk_hash = compute_sha256(f.read())
                if disk_hash != db_hash:
                    click.secho(f"  [MODIFIED] {fname:<30} (Differs from backup: {updated_at})", fg='yellow')
                    modified_count += 1
                else:
                    click.secho(f"  [OK]       {fname:<30} ({db_size} bytes)", fg='green')
                    ok_count += 1

        click.echo(f"\nSummary: {ok_count} OK | {modified_count} Modified | {missing_count} Missing\n")
        return

    # --- MODE 3: RESTORE ---
    if restore_target:
        target_clean = restore_target.strip()
        with sqlite3.connect(BACKUP_DB_PATH) as conn:
            cur = conn.cursor()
            if target_clean.lower() in ('all', 'missing'):
                cur.execute("SELECT filename, source_code FROM script_backups ORDER BY filename")
                rows = cur.fetchall()
            else:
                if not target_clean.lower().endswith('.py'):
                    target_clean += '.py'
                cur.execute("SELECT filename, source_code FROM script_backups WHERE filename = ?", (target_clean,))
                rows = cur.fetchall()

        if not rows:
            click.secho(f"Error: '{restore_target}' was not found in the backup database.", fg='red', bold=True)
            return

        restored_count = 0
        for fname, code in rows:
            disk_path = os.path.join(SCRIPTS_DIR, fname)
            exists_on_disk = os.path.exists(disk_path)

            if target_clean.lower() == 'missing' and exists_on_disk:
                continue

            if exists_on_disk and not force:
                with open(disk_path, 'r', encoding='utf-8') as f:
                    if compute_sha256(f.read()) == compute_sha256(code):
                        click.echo(f"  [Skipped] '{fname}' is already identical to backup.")
                        continue
                if not click.confirm(f"File '{fname}' exists and differs from backup. Overwrite it?"):
                    click.echo(f"  [Skipped] '{fname}' left unchanged.")
                    continue

            with open(disk_path, 'w', encoding='utf-8') as f:
                f.write(code)
            click.secho(f"  [Restored] {fname} -> {disk_path}", fg='green', bold=True)
            restored_count += 1

        if restored_count == 0:
            click.secho("\nNo files needed restoration.", fg='yellow')
        else:
            click.secho(f"\nSuccessfully restored {restored_count} script(s)!", fg='green', bold=True)

if __name__ == "__main__":
    manage_recovery()
