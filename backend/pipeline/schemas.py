from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class JobState:
    run_id: str
    status: str = "processing"
    progress: float = 0.0
    message: str = ""
    result: dict[str, Any] | None = None
    meta: dict[str, Any] = field(default_factory=dict)


RUNS: dict[str, JobState] = {}
