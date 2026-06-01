"""Typer CLI entrypoint for video analytics tasks."""

from __future__ import annotations

import logging
from pathlib import Path

import typer

from video_analytics.dataset_tools import (
    audit_dataset,
    convert_polygons_to_bboxes,
    format_audit_report,
)
from video_analytics.extract_frames import extract_frames
from video_analytics.gpu_tools import format_gpu_report, gpu_diagnostics
from video_analytics.infer import run_video_inference
from video_analytics.train import train_model

app = typer.Typer(help="CLI d'analytics video avec YOLO + OpenCV", no_args_is_help=True)
LOGGER = logging.getLogger(__name__)


def configure_logging(level: str) -> None:
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


@app.command("analyze")
def analyze_command(
    input: Path = typer.Option(..., "--input", help="Video d'entree"),
    output: Path = typer.Option(..., "--output", help="Video de sortie annotee"),
    weights: str = typer.Option(..., "--weights", help="Poids YOLO (.pt)"),
    conf: float = typer.Option(0.25, "--conf", help="Seuil de confiance"),
    iou: float = typer.Option(0.45, "--iou", help="Seuil IoU NMS"),
    device: str = typer.Option("auto", "--device", help="auto | cpu | 0 | 1..."),
    json_out: Path | None = typer.Option(None, "--json", help="JSON detections (optionnel)"),
    mode: str = typer.Option("custom", "--mode", help="custom | baseline"),
    batch_size: int = typer.Option(1, "--batch-size", help="Batch de frames pour l'inference"),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Analyze video and write annotated output video."""

    configure_logging(log_level)

    try:
        result = run_video_inference(
            input_path=input,
            output_path=output,
            weights=weights,
            conf=conf,
            iou=iou,
            device=device,
            mode=mode,
            json_path=json_out,
            batch_size=batch_size,
        )
        typer.echo(
            "Analyse terminee | "
            f"frames={result['frames']} detections={result['detections']} "
            f"mode={result['mode']} device={result['device']}"
        )
    except Exception as exc:
        LOGGER.exception("Echec commande analyze")
        raise typer.Exit(code=1) from exc


@app.command("extract-frames")
def extract_frames_command(
    input: Path = typer.Option(..., "--input", help="Video source"),
    outdir: Path = typer.Option(..., "--outdir", help="Dossier de sortie"),
    fps: float = typer.Option(2.0, "--fps", help="FPS cible pour extraction"),
    image_ext: str = typer.Option("jpg", "--image-ext", help="Extension image"),
    dataset_layout: bool = typer.Option(
        False,
        "--dataset-layout",
        help="Cree la structure YOLO train/val images+labels",
    ),
    val_ratio: float = typer.Option(0.2, "--val-ratio", help="Ratio validation si dataset-layout"),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Extract frames from input video."""

    configure_logging(log_level)

    try:
        count = extract_frames(
            input_path=input,
            outdir=outdir,
            fps=fps,
            image_ext=image_ext,
            dataset_layout=dataset_layout,
            val_ratio=val_ratio,
        )
        typer.echo(f"Extraction terminee | frames={count}")
    except Exception as exc:
        LOGGER.exception("Echec commande extract-frames")
        raise typer.Exit(code=1) from exc


@app.command("train")
def train_command(
    data: Path = typer.Option(..., "--data", help="Chemin data.yaml"),
    model: str = typer.Option("yolov8n.pt", "--model", help="Modele de base YOLO"),
    epochs: int = typer.Option(50, "--epochs", help="Nombre d'epochs"),
    imgsz: int = typer.Option(640, "--imgsz", help="Taille image"),
    device: str = typer.Option("auto", "--device", help="auto | cpu | 0 | 1..."),
    batch: int = typer.Option(16, "--batch", help="Batch size"),
    workers: int = typer.Option(4, "--workers", help="Nombre workers dataloader"),
    project: str = typer.Option("runs/train", "--project", help="Dossier de sortie entrainement"),
    name: str = typer.Option("military3", "--name", help="Nom run"),
    overfit: bool = typer.Option(
        False,
        "--overfit",
        help="Mode overfit volontaire (desactive l'augmentation et pousse la memorisation)",
    ),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Train YOLO model for custom 3-class detection."""

    configure_logging(log_level)

    try:
        output = train_model(
            data=data,
            model=model,
            epochs=epochs,
            imgsz=imgsz,
            device=device,
            batch=batch,
            project=project,
            name=name,
            workers=workers,
            overfit=overfit,
        )
        typer.echo(
            "Entrainement termine | "
            f"save_dir={output['save_dir']} best={output['best']} last={output['last']}"
        )
    except Exception as exc:
        LOGGER.exception("Echec commande train")
        raise typer.Exit(code=1) from exc


@app.command("audit-dataset")
def audit_dataset_command(
    data: Path = typer.Option(..., "--data", help="Chemin data.yaml"),
    json_out: Path | None = typer.Option(None, "--json", help="Export JSON (optionnel)"),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Audit labels/images and detect dataset issues."""

    configure_logging(log_level)

    try:
        report = audit_dataset(data)
        typer.echo(format_audit_report(report))

        if json_out is not None:
            import json

            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            typer.echo(f"Audit JSON ecrit: {json_out}")
    except Exception as exc:
        LOGGER.exception("Echec commande audit-dataset")
        raise typer.Exit(code=1) from exc


@app.command("convert-polygons")
def convert_polygons_command(
    data: Path = typer.Option(..., "--data", help="Chemin data.yaml"),
    inplace: bool = typer.Option(
        True,
        "--inplace/--no-inplace",
        help="Conversion des labels directement dans les fichiers .txt existants",
    ),
    backup: bool = typer.Option(
        True,
        "--backup/--no-backup",
        help="Creer un backup .poly.bak avant ecriture",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Ne rien ecrire, uniquement compter"),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Convert YOLO polygon labels to YOLO bbox labels."""

    configure_logging(log_level)

    try:
        result = convert_polygons_to_bboxes(
            data_yaml=data,
            inplace=inplace,
            backup=backup,
            dry_run=dry_run,
        )
        typer.echo(
            "Conversion terminee | "
            f"converted_lines={result['converted_lines']} touched_files={result['touched_files']} "
            f"invalid_lines={result['invalid_lines']} dry_run={result['dry_run']}"
        )
    except Exception as exc:
        LOGGER.exception("Echec commande convert-polygons")
        raise typer.Exit(code=1) from exc


@app.command("gpu-check")
def gpu_check_command(
    json_out: Path | None = typer.Option(None, "--json", help="Export JSON (optionnel)"),
    log_level: str = typer.Option("INFO", "--log-level", help="DEBUG, INFO, WARNING, ERROR"),
) -> None:
    """Run CUDA/GPU diagnostics for PyTorch + WSL."""

    configure_logging(log_level)

    try:
        report = gpu_diagnostics()
        typer.echo(format_gpu_report(report))
        if json_out is not None:
            import json

            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            typer.echo(f"GPU diagnostic JSON ecrit: {json_out}")
    except Exception as exc:
        LOGGER.exception("Echec commande gpu-check")
        raise typer.Exit(code=1) from exc


def main() -> None:
    """Console script entrypoint."""

    app()


if __name__ == "__main__":
    main()
