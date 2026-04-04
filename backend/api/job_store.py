from __future__ import annotations

import json
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from backend.pipeline.schemas import JobState

APP_ROOT = Path(__file__).resolve().parents[2]
TMP_DIR = APP_ROOT / "backend" / "tmp"
DB_PATH = TMP_DIR / "jobs.sqlite3"
RETENTION_HOURS = 24


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _iso_now() -> str:
    return _utc_now().isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True)


class SQLiteJobStore:
    def __init__(self, db_path: Path, *, retention_hours: int = RETENTION_HOURS) -> None:
        self.db_path = db_path
        self.retention_hours = retention_hours
        self._lock = threading.Lock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._bootstrap()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _bootstrap(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    run_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    progress REAL NOT NULL DEFAULT 0.0,
                    stored_path TEXT NOT NULL DEFAULT '',
                    filename TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    started_at TEXT NOT NULL DEFAULT '',
                    finished_at TEXT NOT NULL DEFAULT '',
                    expires_at TEXT NOT NULL,
                    error_code TEXT NOT NULL DEFAULT '',
                    error_message TEXT NOT NULL DEFAULT '',
                    degraded INTEGER NOT NULL DEFAULT 0,
                    degraded_reasons_json TEXT NOT NULL DEFAULT '[]',
                    result_json TEXT NOT NULL DEFAULT '',
                    video_size_bytes INTEGER NOT NULL DEFAULT 0,
                    upload_copy_ms REAL NOT NULL DEFAULT 0.0,
                    upload_started_at REAL NOT NULL DEFAULT 0.0
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_expires_at ON jobs(expires_at)")
            conn.execute("PRAGMA user_version = 1")
            conn.commit()

    def _default_expiry(self) -> str:
        return (_utc_now() + timedelta(hours=self.retention_hours)).isoformat()

    @staticmethod
    def _row_to_job(row: sqlite3.Row) -> JobState:
        degraded_reasons_json = row["degraded_reasons_json"] or "[]"
        result_json = row["result_json"] or ""
        return JobState(
            run_id=str(row["run_id"]),
            status=str(row["status"]),
            progress=float(row["progress"]),
            stored_path=str(row["stored_path"] or ""),
            filename=str(row["filename"] or ""),
            created_at=str(row["created_at"] or ""),
            updated_at=str(row["updated_at"] or ""),
            started_at=str(row["started_at"] or ""),
            finished_at=str(row["finished_at"] or ""),
            expires_at=str(row["expires_at"] or ""),
            error_code=str(row["error_code"] or ""),
            error_message=str(row["error_message"] or ""),
            degraded=bool(row["degraded"]),
            degraded_reasons=list(json.loads(degraded_reasons_json)),
            result=json.loads(result_json) if result_json else None,
            video_size_bytes=int(row["video_size_bytes"] or 0),
            upload_copy_ms=float(row["upload_copy_ms"] or 0.0),
            upload_started_at=float(row["upload_started_at"] or 0.0),
        )

    def create_job(
        self,
        *,
        run_id: str,
        filename: str,
        stored_path: str,
        progress: float = 0.0,
        status: str = "queued",
        video_size_bytes: int = 0,
        upload_copy_ms: float = 0.0,
        upload_started_at: float = 0.0,
    ) -> JobState:
        now = _iso_now()
        job = JobState(
            run_id=run_id,
            status=status,
            progress=float(progress),
            stored_path=stored_path,
            filename=filename,
            created_at=now,
            updated_at=now,
            expires_at=self._default_expiry(),
            video_size_bytes=int(video_size_bytes),
            upload_copy_ms=float(upload_copy_ms),
            upload_started_at=float(upload_started_at),
        )
        self.put_job(job)
        return job

    def put_job(self, job: JobState) -> None:
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT created_at FROM jobs WHERE run_id = ?", (job.run_id,)).fetchone()
            created_at = job.created_at or (str(existing["created_at"]) if existing else _iso_now())
            updated_at = _iso_now()
            expires_at = job.expires_at or self._default_expiry()
            conn.execute(
                """
                INSERT INTO jobs (
                    run_id, status, progress, stored_path, filename, created_at, updated_at,
                    started_at, finished_at, expires_at, error_code, error_message,
                    degraded, degraded_reasons_json, result_json, video_size_bytes,
                    upload_copy_ms, upload_started_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status = excluded.status,
                    progress = excluded.progress,
                    stored_path = excluded.stored_path,
                    filename = excluded.filename,
                    created_at = jobs.created_at,
                    updated_at = excluded.updated_at,
                    started_at = excluded.started_at,
                    finished_at = excluded.finished_at,
                    expires_at = excluded.expires_at,
                    error_code = excluded.error_code,
                    error_message = excluded.error_message,
                    degraded = excluded.degraded,
                    degraded_reasons_json = excluded.degraded_reasons_json,
                    result_json = excluded.result_json,
                    video_size_bytes = excluded.video_size_bytes,
                    upload_copy_ms = excluded.upload_copy_ms,
                    upload_started_at = excluded.upload_started_at
                """,
                (
                    job.run_id,
                    job.status,
                    float(job.progress),
                    job.stored_path,
                    job.filename,
                    created_at,
                    updated_at,
                    job.started_at,
                    job.finished_at,
                    expires_at,
                    job.error_code,
                    job.error_message,
                    int(bool(job.degraded)),
                    _json_dumps(job.degraded_reasons),
                    _json_dumps(job.result) if job.result is not None else "",
                    int(job.video_size_bytes),
                    float(job.upload_copy_ms),
                    float(job.upload_started_at),
                ),
            )
            conn.commit()

    def get_job(self, run_id: str) -> JobState | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        return self._row_to_job(row)

    def mark_processing(self, run_id: str, *, progress: float = 0.05) -> JobState | None:
        with self._lock, self._connect() as conn:
            now = _iso_now()
            conn.execute(
                """
                UPDATE jobs
                SET status = ?, progress = ?, started_at = CASE WHEN started_at = '' THEN ? ELSE started_at END,
                    updated_at = ?
                WHERE run_id = ?
                """,
                ("processing", float(progress), now, now, run_id),
            )
            conn.commit()
        return self.get_job(run_id)

    def update_progress(self, run_id: str, progress: float) -> JobState | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT status FROM jobs WHERE run_id = ?", (run_id,)).fetchone()
            if row is None or str(row["status"]) != "processing":
                return None
            now = _iso_now()
            conn.execute(
                "UPDATE jobs SET progress = ?, updated_at = ? WHERE run_id = ?",
                (float(max(0.0, min(1.0, progress))), now, run_id),
            )
            conn.commit()
        return self.get_job(run_id)

    def mark_success(
        self,
        run_id: str,
        *,
        result: dict[str, Any],
        degraded: bool,
        degraded_reasons: list[str],
    ) -> JobState | None:
        with self._lock, self._connect() as conn:
            now = _iso_now()
            conn.execute(
                """
                UPDATE jobs
                SET status = ?, progress = ?, updated_at = ?, finished_at = ?, error_code = '',
                    error_message = '', degraded = ?, degraded_reasons_json = ?, result_json = ?
                WHERE run_id = ?
                """,
                (
                    "success",
                    1.0,
                    now,
                    now,
                    int(bool(degraded)),
                    _json_dumps(degraded_reasons),
                    _json_dumps(result),
                    run_id,
                ),
            )
            conn.commit()
        return self.get_job(run_id)

    def mark_error(
        self,
        run_id: str,
        *,
        error_code: str,
        error_message: str,
        degraded: bool = False,
        degraded_reasons: list[str] | None = None,
    ) -> JobState | None:
        with self._lock, self._connect() as conn:
            now = _iso_now()
            conn.execute(
                """
                UPDATE jobs
                SET status = ?, updated_at = ?, finished_at = ?, error_code = ?, error_message = ?,
                    degraded = ?, degraded_reasons_json = ?
                WHERE run_id = ?
                """,
                (
                    "error",
                    now,
                    now,
                    error_code,
                    error_message,
                    int(bool(degraded)),
                    _json_dumps(degraded_reasons or []),
                    run_id,
                ),
            )
            conn.commit()
        return self.get_job(run_id)

    def delete_job(self, run_id: str) -> bool:
        job = self.get_job(run_id)
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM jobs WHERE run_id = ?", (run_id,))
            conn.commit()
        if cur.rowcount and job is not None:
            self._delete_file(job.stored_path)
        return bool(cur.rowcount)

    def expire_jobs(self) -> list[JobState]:
        now = _iso_now()
        expired_jobs: list[JobState] = []
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE status != 'expired' AND expires_at <= ?",
                (now,),
            ).fetchall()
            expired_jobs = [self._row_to_job(row) for row in rows]
            conn.executemany(
                """
                UPDATE jobs
                SET status = 'expired', updated_at = ?, finished_at = CASE WHEN finished_at = '' THEN ? ELSE finished_at END,
                    stored_path = '', result_json = ''
                WHERE run_id = ?
                """,
                [(now, now, job.run_id) for job in expired_jobs],
            )
            conn.commit()
        return expired_jobs

    def iter_run_ids(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT run_id FROM jobs ORDER BY created_at ASC").fetchall()
        return [str(row["run_id"]) for row in rows]

    def count_jobs(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM jobs").fetchone()
        return int(row["n"] if row else 0)

    def clear_all(self) -> None:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT stored_path FROM jobs").fetchall()
            for row in rows:
                self._delete_file(str(row["stored_path"] or ""))
            conn.execute("DELETE FROM jobs")
            conn.commit()

    @staticmethod
    def _delete_file(path_str: str) -> None:
        if not path_str:
            return
        path = Path(path_str)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass


JOB_STORE = SQLiteJobStore(DB_PATH)
