from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from video_analytics.dataset_tools import audit_dataset, convert_polygons_to_bboxes


def _write_image(path: Path, value: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = np.full((64, 64, 3), value, dtype=np.uint8)
    ok = cv2.imwrite(str(path), img)
    assert ok


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _build_dataset(root: Path) -> Path:
    train_img = root / "train" / "images" / "img_001.jpg"
    val_img = root / "val" / "images" / "img_001.jpg"

    _write_image(train_img, 127)
    _write_image(val_img, 127)  # identical content to trigger overlap check

    polygon_label = "0 0.1 0.1 0.3 0.1 0.3 0.4 0.1 0.4\n"
    bbox_label = "1 0.5 0.5 0.2 0.2\n"

    _write_text(root / "train" / "labels" / "img_001.jpg.txt", polygon_label + bbox_label)
    _write_text(root / "val" / "labels" / "img_001.jpg.txt", polygon_label)

    data_yaml = root / "data.yaml"
    data_yaml.write_text(
        "\n".join(
            [
                "path: .",
                "train: train/images",
                "val: val/images",
                "names:",
                "  0: vehicule_militaire",
                "  1: batiment",
                "  2: antenne_satellite",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return data_yaml


def test_audit_dataset_detects_overlap_and_polygons(tmp_path: Path) -> None:
    data_yaml = _build_dataset(tmp_path)

    report = audit_dataset(data_yaml)

    assert report["splits"]["train"]["images"] == 1
    assert report["splits"]["val"]["images"] == 1
    assert report["splits"]["train"]["format_counts"]["polygon"] >= 1
    assert report["train_val_exact_overlap"]["count"] == 1
    assert any("Data leakage" in warning for warning in report["warnings"])


def test_convert_polygons_to_bboxes_inplace(tmp_path: Path) -> None:
    data_yaml = _build_dataset(tmp_path)

    result = convert_polygons_to_bboxes(
        data_yaml=data_yaml,
        inplace=True,
        backup=True,
        dry_run=False,
    )

    assert result["converted_lines"] >= 1
    assert result["touched_files"] >= 1

    label_file = tmp_path / "train" / "labels" / "img_001.jpg.txt"
    backup_file = tmp_path / "train" / "labels" / "img_001.jpg.txt.poly.bak"

    assert backup_file.exists()

    lines = [ln for ln in label_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert lines
    for line in lines:
        assert len(line.split()) == 5
