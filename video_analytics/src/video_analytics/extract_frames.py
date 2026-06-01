"""Frame extraction utilities for dataset creation."""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
from tqdm import tqdm

LOGGER = logging.getLogger(__name__)


def extract_frames(
    input_path: str | Path,
    outdir: str | Path,
    fps: float,
    image_ext: str = "jpg",
    dataset_layout: bool = False,
    val_ratio: float = 0.2,
) -> int:
    """Extract frames at a target FPS.

    If dataset_layout is enabled, creates:
    - outdir/train/images
    - outdir/train/labels
    - outdir/val/images
    - outdir/val/labels
    and distributes extracted frames between train/val.
    """

    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Video d'entree introuvable: {src}")
    if fps <= 0:
        raise ValueError("Le parametre --fps doit etre > 0")
    if not (0.0 <= val_ratio < 1.0):
        raise ValueError("Le parametre --val-ratio doit etre dans [0, 1)")

    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        raise RuntimeError(f"Impossible d'ouvrir la video: {src}")

    source_fps = float(cap.get(cv2.CAP_PROP_FPS))
    if source_fps <= 0:
        LOGGER.warning("FPS source invalide (%s). Fallback a 30", source_fps)
        source_fps = 30.0

    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_step = max(int(round(source_fps / fps)), 1)

    outdir_path = Path(outdir)
    if dataset_layout:
        train_images = outdir_path / "train" / "images"
        train_labels = outdir_path / "train" / "labels"
        val_images = outdir_path / "val" / "images"
        val_labels = outdir_path / "val" / "labels"
        for directory in (train_images, train_labels, val_images, val_labels):
            directory.mkdir(parents=True, exist_ok=True)
    else:
        outdir_path.mkdir(parents=True, exist_ok=True)

    extracted = 0
    train_period = max(int(round(1 / max(val_ratio, 1e-9))), 2) if val_ratio > 0 else 0

    with tqdm(total=frame_count if frame_count > 0 else None, desc="Extract frames") as pbar:
        frame_idx = 0
        saved_idx = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_idx % frame_step == 0:
                filename = f"frame_{saved_idx:06d}.{image_ext}"
                if dataset_layout:
                    is_val = val_ratio > 0 and saved_idx % train_period == 0
                    save_dir = val_images if is_val else train_images
                    output_file = save_dir / filename
                else:
                    output_file = outdir_path / filename

                written = cv2.imwrite(str(output_file), frame)
                if not written:
                    raise RuntimeError(f"Impossible d'ecrire l'image: {output_file}")
                extracted += 1
                saved_idx += 1

            frame_idx += 1
            pbar.update(1)

    cap.release()
    LOGGER.info("Frames extraites: %d", extracted)
    return extracted
