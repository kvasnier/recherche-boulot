from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from video_analytics.draw import draw_detections
from video_analytics.export import JsonExporter
from video_analytics.extract_frames import extract_frames
from video_analytics.schemas import Detection
from video_analytics.video_io import VideoProperties, VideoReader, VideoWriter


def _create_dummy_video(path: Path, frames: int = 12, fps: float = 12.0) -> None:
    width, height = 320, 240
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
    assert writer.isOpened()

    for idx in range(frames):
        frame = np.full((height, width, 3), (idx * 10) % 255, dtype=np.uint8)
        writer.write(frame)

    writer.release()


def test_video_read_write_and_draw(tmp_path: Path) -> None:
    input_video = tmp_path / "in.mp4"
    output_video = tmp_path / "out.mp4"
    json_path = tmp_path / "det.json"

    _create_dummy_video(input_video, frames=8, fps=8.0)

    with VideoReader(input_video) as reader:
        props = reader.properties
        assert props.width == 320
        assert props.height == 240
        assert int(round(props.fps)) == 8

        with VideoWriter(output_video, props) as writer, JsonExporter(json_path) as exporter:
            for frame_index, frame in reader.iter_frames():
                det = Detection(
                    class_name="vehicule_militaire",
                    confidence=0.9,
                    bbox_xyxy=(10.0, 10.0, 120.0, 100.0),
                )
                drawn = draw_detections(frame, [det])
                writer.write(drawn)
                exporter.add_frame(frame_index, [det])

    assert output_video.exists()
    assert json_path.exists()


def test_extract_frames(tmp_path: Path) -> None:
    input_video = tmp_path / "sample.mp4"
    outdir = tmp_path / "frames"

    _create_dummy_video(input_video, frames=10, fps=10.0)

    extracted = extract_frames(
        input_path=input_video,
        outdir=outdir,
        fps=2.0,
    )

    files = sorted(outdir.glob("*.jpg"))
    assert extracted == len(files)
    assert extracted >= 1
