"""Dataset audit and label conversion helpers."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


@dataclass(slots=True)
class SplitPaths:
    """Resolved paths for one dataset split."""

    split_name: str
    images_dir: Path
    labels_dir: Path


def _read_yaml(path: Path) -> dict:
    try:
        import yaml
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("PyYAML est requis pour lire data.yaml") from exc

    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Fichier YAML invalide: {path}")
    return raw


def _normalize_names(raw_names: object) -> dict[int, str]:
    if isinstance(raw_names, list):
        return {idx: str(name) for idx, name in enumerate(raw_names)}
    if isinstance(raw_names, dict):
        normalized: dict[int, str] = {}
        for key, value in raw_names.items():
            normalized[int(key)] = str(value)
        return dict(sorted(normalized.items()))
    return {}


def _resolve_split_images(data_yaml: Path, cfg: dict, split: str) -> Path:
    if split not in cfg:
        raise ValueError(f"Champ '{split}' manquant dans {data_yaml}")

    split_value = str(cfg[split])
    split_path = Path(split_value)
    base_dir = data_yaml.parent.resolve()

    candidates: list[Path] = []
    if split_path.is_absolute():
        candidates.append(split_path)
    else:
        dataset_root = cfg.get("path")
        if dataset_root is not None:
            root_path = Path(str(dataset_root))
            if root_path.is_absolute():
                candidates.append((root_path / split_path).resolve())
            else:
                candidates.append((base_dir / root_path / split_path).resolve())
        candidates.append((base_dir / split_path).resolve())
        candidates.append((Path.cwd() / split_path).resolve())

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return candidates[0]


def _labels_dir_from_images(images_dir: Path) -> Path:
    if images_dir.name == "images":
        return images_dir.parent / "labels"

    parts = list(images_dir.parts)
    for idx, part in enumerate(parts):
        if part == "images":
            parts[idx] = "labels"
            return Path(*parts)

    return images_dir.parent / "labels"


def resolve_dataset_paths(data_yaml: str | Path) -> tuple[dict[int, str], list[SplitPaths]]:
    """Resolve names and train/val image+label directories from data.yaml."""

    data_yaml_path = Path(data_yaml).resolve()
    if not data_yaml_path.exists():
        raise FileNotFoundError(f"data.yaml introuvable: {data_yaml_path}")

    cfg = _read_yaml(data_yaml_path)
    names = _normalize_names(cfg.get("names", {}))

    splits: list[SplitPaths] = []
    for split_name in ("train", "val"):
        images_dir = _resolve_split_images(data_yaml_path, cfg, split_name)
        labels_dir = _labels_dir_from_images(images_dir)
        splits.append(SplitPaths(split_name=split_name, images_dir=images_dir, labels_dir=labels_dir))

    return names, splits


def _iter_images(images_dir: Path) -> list[Path]:
    if not images_dir.exists():
        return []
    return sorted([p for p in images_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS])


def _iter_label_files(labels_dir: Path) -> list[Path]:
    if not labels_dir.exists():
        return []
    return sorted([p for p in labels_dir.glob("*.txt") if p.is_file()])


def _class_name(class_id: int, names: dict[int, str]) -> str:
    return names.get(class_id, f"class_{class_id}")


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _line_format(tokens: list[str]) -> str:
    if len(tokens) == 5:
        return "bbox"
    if len(tokens) > 5 and len(tokens) % 2 == 1:
        return "polygon"
    return "invalid"


def audit_dataset(data_yaml: str | Path) -> dict:
    """Audit dataset consistency, labels and leakage risks."""

    names, splits = resolve_dataset_paths(data_yaml)

    split_reports: dict[str, dict] = {}
    warnings: list[str] = []

    hashes_by_split: dict[str, dict[str, str]] = {}

    for split in splits:
        images = _iter_images(split.images_dir)
        labels = _iter_label_files(split.labels_dir)

        image_stems = {p.stem for p in images}
        label_stems = {p.stem for p in labels}

        missing_labels = sorted([stem for stem in image_stems if stem not in label_stems])
        orphan_labels = sorted([stem for stem in label_stems if stem not in image_stems])

        class_counts: dict[str, int] = {}
        images_per_class: dict[str, int] = {}
        format_counts = {"bbox": 0, "polygon": 0, "invalid": 0}
        invalid_lines = 0

        for label_path in labels:
            seen_in_image: set[str] = set()
            for raw_line in label_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                tokens = line.split()
                fmt = _line_format(tokens)
                format_counts[fmt] += 1

                if fmt == "invalid":
                    invalid_lines += 1
                    continue

                try:
                    class_id = int(float(tokens[0]))
                except ValueError:
                    invalid_lines += 1
                    continue

                cname = _class_name(class_id, names)
                class_counts[cname] = class_counts.get(cname, 0) + 1
                seen_in_image.add(cname)

            for cname in seen_in_image:
                images_per_class[cname] = images_per_class.get(cname, 0) + 1

        split_reports[split.split_name] = {
            "images_dir": str(split.images_dir),
            "labels_dir": str(split.labels_dir),
            "images": len(images),
            "labels": len(labels),
            "missing_labels": len(missing_labels),
            "orphan_labels": len(orphan_labels),
            "format_counts": format_counts,
            "invalid_lines": invalid_lines,
            "class_counts": dict(sorted(class_counts.items())),
            "images_per_class": dict(sorted(images_per_class.items())),
        }

        hashes_by_split[split.split_name] = {img.name: _md5(img) for img in images}

        if len(images) < 20:
            warnings.append(
                f"Split '{split.split_name}' tres petit ({len(images)} images)."
            )
        if format_counts["polygon"] > 0:
            warnings.append(
                f"Split '{split.split_name}' contient des labels polygones. "
                "Pour YOLO detect, convertir en bbox est recommande."
            )

    overlap_same_image_count = 0
    overlap_details: list[str] = []
    train_hashes = hashes_by_split.get("train", {})
    val_hashes = hashes_by_split.get("val", {})
    for name, train_hash in train_hashes.items():
        if name in val_hashes and val_hashes[name] == train_hash:
            overlap_same_image_count += 1
            overlap_details.append(name)

    if overlap_same_image_count > 0:
        warnings.append(
            f"Data leakage: {overlap_same_image_count} image(s) identique(s) entre train et val."
        )

    expected_classes = set(names.values()) if names else set()
    observed = set(split_reports.get("train", {}).get("class_counts", {}).keys())
    missing_classes = sorted(expected_classes - observed)
    if missing_classes:
        warnings.append(f"Classes sans annotation en train: {missing_classes}")

    return {
        "data_yaml": str(Path(data_yaml).resolve()),
        "class_names": names,
        "splits": split_reports,
        "train_val_exact_overlap": {
            "count": overlap_same_image_count,
            "examples": overlap_details[:20],
        },
        "warnings": warnings,
    }


def format_audit_report(report: dict) -> str:
    """Build a human-readable audit summary."""

    lines: list[str] = []
    lines.append(f"data_yaml: {report.get('data_yaml')}")

    class_names = report.get("class_names", {})
    if class_names:
        class_str = ", ".join([f"{idx}:{name}" for idx, name in class_names.items()])
        lines.append(f"classes: {class_str}")

    splits = report.get("splits", {})
    for split_name in ("train", "val"):
        if split_name not in splits:
            continue
        s = splits[split_name]
        lines.append(
            f"[{split_name}] images={s['images']} labels={s['labels']} "
            f"missing_labels={s['missing_labels']} orphan_labels={s['orphan_labels']}"
        )
        lines.append(
            f"[{split_name}] formats bbox={s['format_counts']['bbox']} "
            f"polygon={s['format_counts']['polygon']} invalid={s['format_counts']['invalid']}"
        )
        lines.append(f"[{split_name}] class_counts={json.dumps(s['class_counts'], ensure_ascii=False)}")

    overlap = report.get("train_val_exact_overlap", {})
    lines.append(f"train/val overlap exact images: {overlap.get('count', 0)}")

    warnings = report.get("warnings", [])
    if warnings:
        lines.append("warnings:")
        for warning in warnings:
            lines.append(f"- {warning}")

    return "\n".join(lines)


def _polygon_to_bbox(tokens: list[str]) -> tuple[int, float, float, float, float]:
    class_id = int(float(tokens[0]))
    coords = [float(tok) for tok in tokens[1:]]
    xs = coords[0::2]
    ys = coords[1::2]

    x_min = min(xs)
    y_min = min(ys)
    x_max = max(xs)
    y_max = max(ys)

    # Coordinates are expected normalized in [0, 1].
    x_min = max(0.0, min(1.0, x_min))
    y_min = max(0.0, min(1.0, y_min))
    x_max = max(0.0, min(1.0, x_max))
    y_max = max(0.0, min(1.0, y_max))

    width = max(0.0, x_max - x_min)
    height = max(0.0, y_max - y_min)
    x_center = x_min + width / 2.0
    y_center = y_min + height / 2.0

    return class_id, x_center, y_center, width, height


def _to_bbox_line(tokens: list[str]) -> str:
    fmt = _line_format(tokens)
    if fmt == "bbox":
        class_id = int(float(tokens[0]))
        x_center, y_center, width, height = [float(tok) for tok in tokens[1:5]]
    elif fmt == "polygon":
        class_id, x_center, y_center, width, height = _polygon_to_bbox(tokens)
    else:
        raise ValueError(f"Ligne label invalide: {' '.join(tokens)}")

    return (
        f"{class_id} "
        f"{x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}"
    )


def convert_polygons_to_bboxes(
    data_yaml: str | Path,
    inplace: bool = True,
    backup: bool = True,
    dry_run: bool = False,
) -> dict:
    """Convert polygon labels to YOLO bbox labels for train/val splits."""

    if not inplace:
        raise ValueError("Seul le mode inplace est supporte actuellement (inplace=True).")

    _, splits = resolve_dataset_paths(data_yaml)

    converted_lines = 0
    kept_bbox_lines = 0
    invalid_lines = 0
    touched_files = 0

    for split in splits:
        label_files = _iter_label_files(split.labels_dir)
        for label_path in label_files:
            original_lines = label_path.read_text(encoding="utf-8").splitlines()
            output_lines: list[str] = []
            file_changed = False

            for raw_line in original_lines:
                line = raw_line.strip()
                if not line:
                    continue
                tokens = line.split()
                fmt = _line_format(tokens)

                if fmt == "invalid":
                    invalid_lines += 1
                    continue

                if fmt == "polygon":
                    converted_lines += 1
                    file_changed = True
                else:
                    kept_bbox_lines += 1

                output_lines.append(_to_bbox_line(tokens))

            if file_changed:
                touched_files += 1
                if backup and not dry_run:
                    backup_path = label_path.with_suffix(label_path.suffix + ".poly.bak")
                    if not backup_path.exists():
                        backup_path.write_text("\n".join(original_lines) + "\n", encoding="utf-8")

                if not dry_run:
                    content = "\n".join(output_lines)
                    if content:
                        content += "\n"
                    label_path.write_text(content, encoding="utf-8")

    return {
        "data_yaml": str(Path(data_yaml).resolve()),
        "converted_lines": converted_lines,
        "kept_bbox_lines": kept_bbox_lines,
        "invalid_lines": invalid_lines,
        "touched_files": touched_files,
        "dry_run": dry_run,
        "inplace": inplace,
    }
