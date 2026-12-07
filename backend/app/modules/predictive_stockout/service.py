"""Thread-safe caching and non-blocking background training service for Phase 3."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import threading
from typing import Any
import uuid

from app.core.config import get_settings
from app.modules.predictive_stockout.features import HistoricalSeriesPanel, load_historical_panel
from app.modules.predictive_stockout.models import (
    TrainedModelBundle,
    TrainingMode,
    get_bundle_path,
    load_trained_bundle,
    train_and_evaluate_models,
)
from app.modules.predictive_stockout.risk_ranking import clear_risk_cache


@dataclass
class TrainingJobState:
    job_id: str
    mode: TrainingMode
    seed: int
    status: str  # queued | running | completed | failed
    submitted_at_utc: str
    started_at_utc: str | None = None
    finished_at_utc: str | None = None
    error: str | None = None
    selected_model_name: str | None = None
    training_duration_seconds: float | None = None
    evaluation_duration_seconds: float | None = None
    artifact_path: str | None = None


_LOCK = threading.RLock()
_CACHED_BUNDLE: TrainedModelBundle | None = None
_CACHED_BUNDLE_MTIME: float | None = None
_CACHED_PANEL: HistoricalSeriesPanel | None = None
_CACHED_PANEL_SIG: tuple[str, str, int, int] | None = None
_TRAINING_JOBS: dict[str, TrainingJobState] = {}
_ACTIVE_JOB_ID: str | None = None


def invalidate_runtime_caches() -> None:
    """Clear in-memory panel, model bundle, and risk ranking caches."""
    global _CACHED_BUNDLE, _CACHED_BUNDLE_MTIME, _CACHED_PANEL, _CACHED_PANEL_SIG
    with _LOCK:
        _CACHED_BUNDLE = None
        _CACHED_BUNDLE_MTIME = None
        _CACHED_PANEL = None
        _CACHED_PANEL_SIG = None
        clear_risk_cache()


def get_cached_panel(db_path: Path | None = None) -> HistoricalSeriesPanel:
    """Return cached HistoricalSeriesPanel synchronized with active SQLite dataset."""
    global _CACHED_PANEL, _CACHED_PANEL_SIG
    settings = get_settings()
    target_db = Path(db_path) if db_path is not None else settings.resolved_db_path

    from app.db.connection import db_session

    with db_session(target_db, read_only=True) as conn:
        meta = conn.execute(
            "SELECT preset, seed, end_date, num_days FROM dataset_metadata WHERE id = 1"
        ).fetchone()
        if meta is None:
            raise RuntimeError("Dataset is not initialized in SQLite. Generate dataset first.")
        sig = (str(target_db), str(meta["preset"]), int(meta["seed"]), int(meta["num_days"]))

    with _LOCK:
        if _CACHED_PANEL is not None and _CACHED_PANEL_SIG == sig:
            return _CACHED_PANEL
        panel = load_historical_panel(target_db)
        _CACHED_PANEL = panel
        _CACHED_PANEL_SIG = sig
        return panel


def get_active_bundle(models_dir: Path | None = None) -> TrainedModelBundle | None:
    """Return cached TrainedModelBundle if persisted on disk, else None."""
    global _CACHED_BUNDLE, _CACHED_BUNDLE_MTIME
    settings = get_settings()
    target_dir = Path(models_dir) if models_dir is not None else settings.resolved_models_dir
    bundle_path = get_bundle_path(target_dir)

    if not bundle_path.exists():
        with _LOCK:
            _CACHED_BUNDLE = None
            _CACHED_BUNDLE_MTIME = None
        return None

    mtime = bundle_path.stat().st_mtime
    with _LOCK:
        if _CACHED_BUNDLE is not None and _CACHED_BUNDLE_MTIME == mtime:
            return _CACHED_BUNDLE
        loaded = load_trained_bundle(target_dir)
        _CACHED_BUNDLE = loaded
        _CACHED_BUNDLE_MTIME = mtime
        return loaded


def get_bundle_file_size_bytes(models_dir: Path | None = None) -> int | None:
    """Return serialized bundle size in bytes if present."""
    settings = get_settings()
    target_dir = Path(models_dir) if models_dir is not None else settings.resolved_models_dir
    bundle_path = get_bundle_path(target_dir)
    if not bundle_path.exists():
        return None
    return int(bundle_path.stat().st_size)


def get_job_state(job_id: str) -> TrainingJobState | None:
    with _LOCK:
        return _TRAINING_JOBS.get(job_id)


def get_latest_job_state() -> TrainingJobState | None:
    with _LOCK:
        if _ACTIVE_JOB_ID and _ACTIVE_JOB_ID in _TRAINING_JOBS:
            return _TRAINING_JOBS[_ACTIVE_JOB_ID]
        if not _TRAINING_JOBS:
            return None
        return list(_TRAINING_JOBS.values())[-1]


def _run_training_job(
    job_id: str,
    *,
    mode: TrainingMode,
    seed: int,
    db_path: Path,
    models_dir: Path,
) -> None:
    global _ACTIVE_JOB_ID
    with _LOCK:
        job = _TRAINING_JOBS[job_id]
        job.status = "running"
        job.started_at_utc = datetime.now(timezone.utc).isoformat()

    try:
        bundle, saved_path = train_and_evaluate_models(
            db_path=db_path,
            models_dir=models_dir,
            mode=mode,
            seed=seed,
            save_artifact=True,
        )
        invalidate_runtime_caches()
        with _LOCK:
            job.status = "completed"
            job.finished_at_utc = datetime.now(timezone.utc).isoformat()
            job.selected_model_name = bundle.selected_model_name
            job.training_duration_seconds = bundle.training_duration_seconds
            job.evaluation_duration_seconds = bundle.evaluation_duration_seconds
            job.artifact_path = str(saved_path) if saved_path else None
            if _ACTIVE_JOB_ID == job_id:
                _ACTIVE_JOB_ID = None
    except Exception as exc:  # pragma: no cover - defensive background error capture
        with _LOCK:
            job.status = "failed"
            job.finished_at_utc = datetime.now(timezone.utc).isoformat()
            job.error = str(exc)
            if _ACTIVE_JOB_ID == job_id:
                _ACTIVE_JOB_ID = None


def submit_training_job(
    *,
    mode: TrainingMode = "demo",
    seed: int | None = None,
    background: bool = True,
    db_path: Path | None = None,
    models_dir: Path | None = None,
) -> TrainingJobState:
    """Start model training in a non-blocking background thread (or synchronously if requested)."""
    global _ACTIVE_JOB_ID
    settings = get_settings()
    active_seed = settings.default_random_seed if seed is None else int(seed)
    target_db = Path(db_path) if db_path is not None else settings.resolved_db_path
    target_dir = Path(models_dir) if models_dir is not None else settings.resolved_models_dir

    with _LOCK:
        if _ACTIVE_JOB_ID is not None:
            existing = _TRAINING_JOBS.get(_ACTIVE_JOB_ID)
            if existing is not None and existing.status in {"queued", "running"}:
                return existing

        job_id = f"TRN-{uuid.uuid4().hex[:10]}"
        job = TrainingJobState(
            job_id=job_id,
            mode=mode,
            seed=active_seed,
            status="queued",
            submitted_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        _TRAINING_JOBS[job_id] = job
        _ACTIVE_JOB_ID = job_id

    if not background:
        _run_training_job(
            job_id,
            mode=mode,
            seed=active_seed,
            db_path=target_db,
            models_dir=target_dir,
        )
        return _TRAINING_JOBS[job_id]

    worker = threading.Thread(
        target=_run_training_job,
        args=(job_id,),
        kwargs={
            "mode": mode,
            "seed": active_seed,
            "db_path": target_db,
            "models_dir": target_dir,
        },
        daemon=True,
        name=f"mednexus-train-{job_id}",
    )
    worker.start()
    return job
