"""Utilities to render detections on frames."""

from __future__ import annotations

from typing import Iterable

import cv2
import numpy as np

from video_analytics.schemas import Detection

COLOR_MAP: dict[str, tuple[int, int, int]] = {
    "vehicule_militaire": (50, 205, 50),
    "batiment": (0, 165, 255),
    "antenne_satellite": (220, 20, 60),
}
DEFAULT_COLOR = (255, 255, 0)


def _clamp_bbox(
    bbox_xyxy: tuple[float, float, float, float],
    width: int,
    height: int,
) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = bbox_xyxy
    x1_i = max(0, min(int(round(x1)), width - 1))
    y1_i = max(0, min(int(round(y1)), height - 1))
    x2_i = max(0, min(int(round(x2)), width - 1))
    y2_i = max(0, min(int(round(y2)), height - 1))
    return x1_i, y1_i, x2_i, y2_i


def draw_detections(
    frame: np.ndarray,
    detections: Iterable[Detection],
    line_thickness: int = 2,
) -> np.ndarray:
    """Render bounding boxes, labels and confidence scores on a frame."""

    output = frame.copy()
    height, width = output.shape[:2]

    for det in detections:
        color = COLOR_MAP.get(det.class_name, DEFAULT_COLOR)
        x1, y1, x2, y2 = _clamp_bbox(det.bbox_xyxy, width, height)

        cv2.rectangle(output, (x1, y1), (x2, y2), color, line_thickness)

        label = f"{det.class_name} {det.confidence:.2f}"
        (text_w, text_h), baseline = cv2.getTextSize(
            label,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            2,
        )

        text_y_top = max(0, y1 - text_h - baseline - 4)
        text_y_bottom = text_y_top + text_h + baseline + 4
        text_x_right = min(width - 1, x1 + text_w + 6)

        cv2.rectangle(
            output,
            (x1, text_y_top),
            (text_x_right, text_y_bottom),
            color,
            thickness=-1,
        )
        cv2.putText(
            output,
            label,
            (x1 + 3, text_y_bottom - baseline - 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )

    return output
