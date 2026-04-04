from __future__ import annotations

from collections.abc import Iterator, MutableMapping
from dataclasses import dataclass, field
from typing import Any


@dataclass
class JobState:
    run_id: str
    status: str = "queued"
    progress: float = 0.0
    stored_path: str = ""
    filename: str = ""
    created_at: str = ""
    updated_at: str = ""
    started_at: str = ""
    finished_at: str = ""
    expires_at: str = ""
    error_code: str = ""
    error_message: str = ""
    degraded: bool = False
    degraded_reasons: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    video_size_bytes: int = 0
    upload_copy_ms: float = 0.0
    upload_started_at: float = 0.0

    @property
    def message(self) -> str:
        return self.error_message

    @message.setter
    def message(self, value: str) -> None:
        self.error_message = value


class _RunRegistry(MutableMapping[str, JobState]):
    def __getitem__(self, key: str) -> JobState:
        from backend.api.job_store import JOB_STORE

        job = JOB_STORE.get_job(key)
        if job is None:
            raise KeyError(key)
        return job

    def __setitem__(self, key: str, value: JobState) -> None:
        from backend.api.job_store import JOB_STORE

        if value.run_id != key:
            value = JobState(**{**value.__dict__, "run_id": key})
        JOB_STORE.put_job(value)

    def __delitem__(self, key: str) -> None:
        from backend.api.job_store import JOB_STORE

        removed = JOB_STORE.delete_job(key)
        if not removed:
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        from backend.api.job_store import JOB_STORE

        yield from JOB_STORE.iter_run_ids()

    def __len__(self) -> int:
        from backend.api.job_store import JOB_STORE

        return JOB_STORE.count_jobs()

    def clear(self) -> None:
        from backend.api.job_store import JOB_STORE

        JOB_STORE.clear_all()

    def get(self, key: str, default: JobState | None = None) -> JobState | None:
        try:
            return self[key]
        except KeyError:
            return default


RUNS: MutableMapping[str, JobState] = _RunRegistry()
