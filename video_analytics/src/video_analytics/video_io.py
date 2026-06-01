"""Video reading/writing helpers with property preservation."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class VideoProperties:
    """Captured input video properties used to configure the writer."""

    fps: float
    width: int
    height: int
    frame_count: int
    fourcc: int


def _decode_fourcc(value: int) -> str:
    chars = [chr((value >> 8 * idx) & 0xFF) for idx in range(4)]
    return "".join(chars)


def _default_fourcc_for_extension(suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".avi":
        return "XVID"
    return "mp4v"


class VideoReader:
    """Context-managed video reader."""

    def __init__(self, input_path: str | Path) -> None:
        self.input_path = Path(input_path)
        self._cap: cv2.VideoCapture | None = None
        self.properties: VideoProperties | None = None

    def __enter__(self) -> "VideoReader":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        self.close()

    def open(self) -> None:
        if not self.input_path.exists():
            raise FileNotFoundError(f"Video d'entree introuvable: {self.input_path}")
        self._cap = cv2.VideoCapture(str(self.input_path))
        if not self._cap.isOpened():
            raise RuntimeError(f"Impossible d'ouvrir la video: {self.input_path}")

        fps = float(self._cap.get(cv2.CAP_PROP_FPS))
        if fps <= 0:
            LOGGER.warning("FPS invalide detecte (%s). Fallback a 30.", fps)
            fps = 30.0

        self.properties = VideoProperties(
            fps=fps,
            width=int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            height=int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            frame_count=int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            fourcc=int(self._cap.get(cv2.CAP_PROP_FOURCC)),
        )

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def iter_frames(self) -> Iterator[tuple[int, np.ndarray]]:
        if self._cap is None:
            raise RuntimeError("VideoReader non ouvert.")

        frame_index = 0
        while True:
            ok, frame = self._cap.read()
            if not ok:
                break
            yield frame_index, frame
            frame_index += 1


class VideoWriter:
    """Context-managed video writer preserving input properties."""

    def __init__(self, output_path: str | Path, properties: VideoProperties) -> None:
        self.output_path = Path(output_path)
        self.properties = properties
        self._writer: cv2.VideoWriter | None = None

    def __enter__(self) -> "VideoWriter":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        self.close()

    def open(self) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        candidate_codes: list[str] = []
        decoded = _decode_fourcc(self.properties.fourcc)
        if all(ch.isalnum() for ch in decoded):
            candidate_codes.append(decoded)
        candidate_codes.append(_default_fourcc_for_extension(self.output_path.suffix))
        if "mp4v" not in candidate_codes:
            candidate_codes.append("mp4v")
        if "XVID" not in candidate_codes:
            candidate_codes.append("XVID")

        for code in candidate_codes:
            fourcc = cv2.VideoWriter_fourcc(*code)
            writer = cv2.VideoWriter(
                str(self.output_path),
                fourcc,
                self.properties.fps,
                (self.properties.width, self.properties.height),
            )
            if writer.isOpened():
                self._writer = writer
                LOGGER.info("Video writer initialise avec codec=%s", code)
                return
            writer.release()

        raise RuntimeError(f"Impossible d'initialiser le writer: {self.output_path}")

    def write(self, frame: np.ndarray) -> None:
        if self._writer is None:
            raise RuntimeError("VideoWriter non ouvert.")

        h, w = frame.shape[:2]
        if w != self.properties.width or h != self.properties.height:
            raise ValueError(
                "Dimensions frame invalides pour l'ecriture: "
                f"attendu={(self.properties.width, self.properties.height)} "
                f"recu={(w, h)}"
            )
        self._writer.write(frame)

    def close(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None
