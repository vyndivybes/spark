"""Incremental Three.js Stage manager with visual screenshot verification gate."""

from __future__ import annotations

import io
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, ImageStat


@dataclass(frozen=True)
class StageCheckResult:
    ok: bool
    reason: str
    mean_luminance: float = 0.0


def verify_stage_screenshot(image_bytes: bytes, min_luminance: float = 2.0, min_stddev: float = 1.5) -> StageCheckResult:
    """Reject empty, all-black, or flat/blank stage screenshots before swapping."""
    if not image_bytes:
        return StageCheckResult(ok=False, reason="Empty screenshot.")
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
    except Exception as exc:
        return StageCheckResult(ok=False, reason=f"Invalid image: {exc}")

    stat = ImageStat.Stat(img)
    mean = float(stat.mean[0])
    stddev = float(stat.stddev[0])
    if mean < min_luminance:
        return StageCheckResult(ok=False, reason="Screenshot is black/blank.", mean_luminance=mean)
    if stddev < min_stddev:
        return StageCheckResult(ok=False, reason="Screenshot has no visual detail.", mean_luminance=mean)
    return StageCheckResult(ok=True, reason="Visual check passed.", mean_luminance=mean)


class StageManager:
    """Manages versioned 3D stage builds and atomic swap after visual verification."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.versions_dir = self.root / "versions"
        self.current_dir = self.root / "current"
        self.revision = 0

    def create_draft(self, files: dict[str, str]) -> Path:
        self.versions_dir.mkdir(parents=True, exist_ok=True)
        next_num = len(list(self.versions_dir.glob("v*"))) + 1
        draft = self.versions_dir / f"v{next_num}"
        draft.mkdir(parents=True, exist_ok=True)
        for rel, content in files.items():
            target = draft / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return draft

    def promote_if_verified(self, draft_dir: Path, screenshot_bytes: bytes) -> tuple[bool, StageCheckResult]:
        check = verify_stage_screenshot(screenshot_bytes)
        if not check.ok:
            return False, check
        staging = self.root / "current.next"
        if staging.exists():
            shutil.rmtree(staging)
        shutil.copytree(draft_dir, staging)
        if self.current_dir.exists():
            shutil.rmtree(self.current_dir)
        staging.rename(self.current_dir)
        self.revision += 1
        return True, check
