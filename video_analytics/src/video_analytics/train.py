"""YOLO training helper for custom 3-class model."""

from __future__ import annotations

import logging
import os
from pathlib import Path

LOGGER = logging.getLogger(__name__)


def resolve_device(device: str) -> str:
    """Resolve device option to Ultralytics-compatible string."""

    if device != "auto":
        return device

    try:
        import torch

        return "0" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def train_model(
    data: str | Path,
    model: str,
    epochs: int,
    imgsz: int,
    device: str,
    batch: int,
    project: str,
    name: str,
    workers: int,
    overfit: bool = False,
) -> dict[str, str]:
    """Launch Ultralytics YOLO training and return output paths."""

    data_path = Path(data)
    if not data_path.exists():
        raise FileNotFoundError(f"Fichier data.yaml introuvable: {data_path}")

    resolved_device = resolve_device(device)
    LOGGER.info("Demarrage entrainement YOLO avec device=%s", resolved_device)
    project_path = Path(project)
    if not project_path.is_absolute():
        project_path = (Path.cwd() / project_path).resolve()

    from ultralytics import YOLO

    train_kwargs: dict = {
        "data": str(data_path),
        "epochs": epochs,
        "imgsz": imgsz,
        "device": resolved_device,
        "batch": batch,
        "workers": workers,
        "project": str(project_path),
        "name": name,
        "exist_ok": True,
    }

    if overfit:
        # Overfit profile: reduce augmentation and keep deterministic inputs.
        train_kwargs.update(
            {
                "augment": False,
                "mosaic": 0.0,
                "mixup": 0.0,
                "copy_paste": 0.0,
                "erasing": 0.0,
                "fliplr": 0.0,
                "flipud": 0.0,
                "hsv_h": 0.0,
                "hsv_s": 0.0,
                "hsv_v": 0.0,
                "degrees": 0.0,
                "translate": 0.0,
                "scale": 0.0,
                "shear": 0.0,
                "perspective": 0.0,
                "close_mosaic": 0,
                "patience": 0,
                "rect": True,
            }
        )

    if resolved_device != "cpu":
        # Workaround for certain WSL setups where default lazy loading fails.
        os.environ.setdefault("CUDA_MODULE_LOADING", "LAZY")

    yolo = YOLO(model)
    result = yolo.train(**train_kwargs)

    save_dir = Path(getattr(result, "save_dir", project_path / name))
    best = save_dir / "weights" / "best.pt"
    last = save_dir / "weights" / "last.pt"

    output = {
        "save_dir": str(save_dir),
        "best": str(best),
        "last": str(last),
    }
    LOGGER.info("Entrainement termine. best=%s", best)
    return output
