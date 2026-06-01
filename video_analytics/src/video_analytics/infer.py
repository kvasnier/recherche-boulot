"""Video inference pipeline using Ultralytics YOLO."""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from tqdm import tqdm

from video_analytics.draw import draw_detections
from video_analytics.export import JsonExporter
from video_analytics.schemas import Detection
from video_analytics.video_io import VideoReader, VideoWriter

LOGGER = logging.getLogger(__name__)

TARGET_CLASSES = {"vehicule_militaire", "batiment", "antenne_satellite"}
CUSTOM_NAME_ALIASES = {
    "military_vehicle": "vehicule_militaire",
    "vehicle_military": "vehicule_militaire",
    "vehicule_militaire": "vehicule_militaire",
    "building": "batiment",
    "batiment": "batiment",
    "satellite_antenna": "antenne_satellite",
    "satellite-dish": "antenne_satellite",
    "satellite dish": "antenne_satellite",
    "antenne_satellite": "antenne_satellite",
}


@dataclass(slots=True)
class BaselineClassMapper:
    """Approximate mapping from COCO-like class names to requested target classes."""

    mapping: dict[str, set[str]]

    @classmethod
    def default(cls) -> "BaselineClassMapper":
        return cls(
            mapping={
                "vehicule_militaire": {"truck", "car", "bus", "train"},
                "batiment": set(),
                "antenne_satellite": {"tv", "remote", "cell phone"},
            }
        )

    def validate_coverage(self, model_names: Iterable[str]) -> None:
        available = {name.lower() for name in model_names}
        for target_name, sources in self.mapping.items():
            if not sources:
                LOGGER.warning(
                    "Mode baseline: aucun proxy fiable pour la classe '%s' dans COCO.",
                    target_name,
                )
                continue
            matched = sorted(s for s in sources if s in available)
            if not matched:
                LOGGER.warning(
                    "Mode baseline: aucun proxy disponible pour '%s'. sources attendues=%s",
                    target_name,
                    sorted(sources),
                )
            else:
                LOGGER.info(
                    "Mode baseline: '%s' approxime par classes COCO %s",
                    target_name,
                    matched,
                )

    def map_class(self, source_class_name: str) -> str | None:
        src = source_class_name.lower()
        for target, sources in self.mapping.items():
            if src in sources:
                return target
        return None


def resolve_device(device: str) -> str:
    """Resolve device option to Ultralytics-compatible string."""

    if device != "auto":
        return device

    try:
        import torch

        return "0" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def _normalize_custom_class(model_class_name: str) -> str | None:
    normalized = CUSTOM_NAME_ALIASES.get(model_class_name.lower(), model_class_name.lower())
    if normalized in TARGET_CLASSES:
        return normalized
    return None


def _iter_batches(
    frame_iter: Iterable[tuple[int, np.ndarray]],
    batch_size: int,
) -> Iterable[list[tuple[int, np.ndarray]]]:
    batch: list[tuple[int, np.ndarray]] = []
    for item in frame_iter:
        batch.append(item)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def _extract_detections(
    result,
    mode: str,
    names_by_id: dict[int, str],
    baseline_mapper: BaselineClassMapper | None,
) -> list[Detection]:
    detections: list[Detection] = []

    if result.boxes is None or len(result.boxes) == 0:
        return detections

    for box in result.boxes:
        cls_id = int(box.cls[0].item())
        score = float(box.conf[0].item())
        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]

        model_class_name = names_by_id.get(cls_id, str(cls_id))

        if mode == "baseline":
            if baseline_mapper is None:
                continue
            class_name = baseline_mapper.map_class(model_class_name)
            if class_name is None:
                continue
        else:
            class_name = _normalize_custom_class(model_class_name)
            if class_name is None:
                continue

        detections.append(
            Detection(
                class_name=class_name,
                confidence=score,
                bbox_xyxy=(x1, y1, x2, y2),
            )
        )

    return detections


def run_video_inference(
    input_path: str | Path,
    output_path: str | Path,
    weights: str,
    conf: float,
    iou: float,
    device: str,
    mode: str,
    json_path: str | Path | None,
    batch_size: int,
) -> dict[str, int | str]:
    """Run frame-by-frame inference on a video and write an annotated output video."""

    if mode not in {"baseline", "custom"}:
        raise ValueError("mode doit etre l'un de: baseline, custom")
    if not (0.0 <= conf <= 1.0):
        raise ValueError("conf doit etre entre 0 et 1")
    if not (0.0 <= iou <= 1.0):
        raise ValueError("iou doit etre entre 0 et 1")
    if batch_size <= 0:
        raise ValueError("batch_size doit etre >= 1")

    resolved_device = resolve_device(device)
    LOGGER.info("Chargement modele YOLO: %s (device=%s)", weights, resolved_device)

    from ultralytics import YOLO

    model = YOLO(weights)
    raw_names = model.names
    names_by_id = (
        {int(idx): str(name) for idx, name in raw_names.items()}
        if isinstance(raw_names, dict)
        else {idx: str(name) for idx, name in enumerate(raw_names)}
    )

    baseline_mapper = BaselineClassMapper.default() if mode == "baseline" else None
    if baseline_mapper is not None:
        baseline_mapper.validate_coverage(names_by_id.values())

    input_path_obj = Path(input_path)
    output_path_obj = Path(output_path)

    processed_frames = 0
    kept_detections = 0

    with VideoReader(input_path_obj) as reader, VideoWriter(
        output_path_obj,
        reader.properties,
    ) as writer:
        exporter: JsonExporter | None = None
        if json_path is not None:
            exporter = JsonExporter(json_path)
            exporter.open()

        try:
            total = reader.properties.frame_count if reader.properties.frame_count > 0 else None
            with tqdm(total=total, desc="Inference video") as pbar:
                for batch in _iter_batches(reader.iter_frames(), batch_size=batch_size):
                    frame_indices = [idx for idx, _ in batch]
                    frames = [frm for _, frm in batch]

                    results = model.predict(
                        source=frames,
                        conf=conf,
                        iou=iou,
                        device=resolved_device,
                        verbose=False,
                    )

                    for frame_index, frame, result in zip(frame_indices, frames, results):
                        detections = _extract_detections(
                            result=result,
                            mode=mode,
                            names_by_id=names_by_id,
                            baseline_mapper=baseline_mapper,
                        )
                        kept_detections += len(detections)

                        drawn = draw_detections(frame, detections)
                        writer.write(drawn)

                        if exporter is not None:
                            exporter.add_frame(frame_index=frame_index, detections=detections)

                        processed_frames += 1
                        pbar.update(1)
        finally:
            if exporter is not None:
                exporter.close()

    return {
        "input": str(input_path_obj),
        "output": str(output_path_obj),
        "frames": processed_frames,
        "detections": kept_detections,
        "device": resolved_device,
        "mode": mode,
    }
