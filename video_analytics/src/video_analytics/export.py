"""JSON export helpers for per-frame detections."""

from __future__ import annotations

import json
from pathlib import Path

from video_analytics.schemas import Detection


class JsonExporter:
    """Stream detections to a JSON file as {"frames": [...]} without buffering all frames."""

    def __init__(self, output_path: str | Path) -> None:
        self.output_path = Path(output_path)
        self._fp = None
        self._written_frames = 0

    def __enter__(self) -> "JsonExporter":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        self.close()

    def open(self) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self._fp = self.output_path.open("w", encoding="utf-8")
        self._fp.write('{"frames":[\n')

    def add_frame(self, frame_index: int, detections: list[Detection]) -> None:
        if self._fp is None:
            raise RuntimeError("JsonExporter non ouvert.")

        payload = {
            "frame_index": frame_index,
            "detections": [
                {
                    "class_name": det.class_name,
                    "confidence": round(det.confidence, 6),
                    "bbox_xyxy": [round(value, 3) for value in det.bbox_xyxy],
                }
                for det in detections
            ],
        }

        if self._written_frames > 0:
            self._fp.write(",\n")
        self._fp.write(json.dumps(payload, ensure_ascii=False))
        self._written_frames += 1

    def close(self) -> None:
        if self._fp is not None:
            self._fp.write("\n]}\n")
            self._fp.close()
            self._fp = None
