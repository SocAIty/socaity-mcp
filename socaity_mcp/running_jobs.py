"""Registry of jobs this process is currently running.

A job handle only exists inside the ``run_service`` call that created it, but the
agent cancels or inspects the job from a *different* MCP request. This registry is
the bridge. Entries are keyed by platform job id and carry the fingerprint of the
credential that started them, so one caller can never cancel another caller's job.
"""

from __future__ import annotations

import hashlib
from threading import Lock
from typing import Dict, Optional, Tuple

from fastsdk import APISeex


def fingerprint(api_key: str) -> str:
    """Stable, non-reversible id of a credential."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


class RunningJobs:
    """Thread-safe map of platform job id to (owner fingerprint, job handle)."""

    def __init__(self) -> None:
        self._jobs: Dict[str, Tuple[str, APISeex]] = {}
        self._lock = Lock()

    def add(self, job_id: str, job: APISeex, api_key: str) -> None:
        with self._lock:
            self._jobs[job_id] = (fingerprint(api_key), job)

    def get(self, job_id: str, api_key: str) -> Optional[APISeex]:
        """Return the handle only when the caller started it."""
        with self._lock:
            entry = self._jobs.get(job_id)
        if entry is None or entry[0] != fingerprint(api_key):
            return None
        return entry[1]

    def remove(self, job_id: Optional[str]) -> None:
        if job_id is None:
            return
        with self._lock:
            self._jobs.pop(job_id, None)


running_jobs = RunningJobs()
