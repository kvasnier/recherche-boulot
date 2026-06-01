"""Shared data structures for detections and video metadata."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Detection:
    """Single object detection in xyxy image coordinates."""

    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]


@dataclass(slots=True)
class FrameDetections:
    """Detections attached to a specific frame index."""

    frame_index: int
    detections: list[Detection]
