"""Uploaded CVs live in one folder per candidate so they can be erased with the profile."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from .. import config

ALLOWED_CV_EXTENSIONS = {".pdf", ".docx", ".txt"}


def incoming_path(extension: str) -> Path:
    """A scratch path for a file that has not been matched to a candidate yet."""
    folder = config.UPLOADS_DIR / "_incoming"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{uuid.uuid4().hex}{extension}"


def candidate_dir(candidate_id: int) -> Path:
    return config.UPLOADS_DIR / str(candidate_id)


def attach(tmp_path: Path, candidate_id: int) -> Path:
    """Move a scratch upload into the candidate's folder."""
    folder = candidate_dir(candidate_id)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / tmp_path.name
    shutil.move(str(tmp_path), str(dest))
    return dest


def delete_all(candidate_id: int) -> int:
    """Remove every stored file for a candidate; return how many were deleted."""
    folder = candidate_dir(candidate_id)
    if not folder.is_dir():
        return 0
    count = sum(1 for p in folder.rglob("*") if p.is_file())
    shutil.rmtree(folder, ignore_errors=True)
    return count
