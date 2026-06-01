# Video Analytics CLI (YOLO + OpenCV)

Application CLI Python pour faire de l'analytics vidéo sur des environnements simulés 3D.

Classes cibles:
- `vehicule_militaire`
- `batiment`
- `antenne_satellite`

## Choix technique (bref)

- **Ultralytics YOLO** pour la détection: pratique, rapide à fine-tuner, support CPU/GPU natif.
- **OpenCV** pour I/O vidéo: lecture frame par frame, écriture vidéo annotée avec FPS/résolution conservés.
- **Typer** pour une CLI simple, lisible et robuste.

## Fonctionnalités

- Entrée vidéo: `mp4/avi/mov/mkv` (via OpenCV).
- Sortie vidéo annotée: bounding boxes + label + score.
- Export JSON optionnel par frame.
- Mode `baseline` (sans entraînement custom, mapping approximatif).
- Mode `custom` (recommandé, fine-tuning sur 3 classes métier).
- Exécution CPU par défaut, GPU CUDA auto si disponible (`--device auto`).
- Logs, gestion d'erreurs, progression (`tqdm`).
- Tests minimaux inclus.

## Arborescence

```text
video_analytics/
├── pyproject.toml
├── .gitignore
├── README.md
├── data/
│   ├── .gitkeep
│   └── data.yaml.example
├── src/
│   └── video_analytics/
│       ├── __init__.py
│       ├── app.py
│       ├── video_io.py
│       ├── infer.py
│       ├── draw.py
│       ├── export.py
│       ├── dataset_tools.py
│       ├── gpu_tools.py
│       ├── train.py
│       ├── extract_frames.py
│       └── schemas.py
└── tests/
    ├── test_video_pipeline.py
    └── test_dataset_tools.py
```

## Hypothèses

- Python `>= 3.10`.
- Dépendance principale: `ultralytics>=8.2.0`.
- Noms de classes recommandés en mode custom: `vehicule_militaire`, `batiment`, `antenne_satellite`.
- En mode baseline, les correspondances COCO sont **approximatives** et potentiellement faibles pour ce cas métier.

## Installation (commandes exactes)

```bash
cd /home/blod/projects/video_analytics
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m pip install -e .[dev]
```

Vérifier la CLI:

```bash
video-analytics --help
```

## CLI

### 1) Analyse vidéo

Commande principale demandée:

```bash
video-analytics analyze \
  --input input.mp4 \
  --output out.mp4 \
  --weights path/to/weights.pt \
  --conf 0.25 \
  --iou 0.45 \
  --device auto \
  --json out.json
```

Options utiles:
- `--mode custom|baseline` (défaut `custom`)
- `--batch-size 1` (augmenter si RAM/CPU/GPU dispo)
- `--log-level INFO|DEBUG|WARNING|ERROR`

### 2) Extraction de frames

Commande demandée:

```bash
video-analytics extract-frames \
  --input input.mp4 \
  --outdir data/images \
  --fps 2
```

Créer directement une structure dataset YOLO train/val:

```bash
video-analytics extract-frames \
  --input input.mp4 \
  --outdir data \
  --fps 2 \
  --dataset-layout \
  --val-ratio 0.2
```

### 3) Entraînement custom

Commande demandée:

```bash
video-analytics train \
  --data data/data.yaml \
  --model yolov8n.pt \
  --epochs 50 \
  --imgsz 640 \
  --device auto
```

Optionnel:
- `--batch 16`
- `--workers 4`
- `--project runs/train`
- `--name military3`
- `--overfit` (désactive les augmentations pour mémoriser un dataset simple)

### 4) Audit dataset

```bash
video-analytics audit-dataset \
  --data data/data.yaml \
  --json outputs/dataset_audit.json
```

### 5) Conversion polygones -> bbox (YOLO detect)

```bash
video-analytics convert-polygons \
  --data data/data.yaml \
  --inplace \
  --backup
```

Mode simulation sans écriture:

```bash
video-analytics convert-polygons \
  --data data/data.yaml \
  --dry-run
```

### 6) Diagnostic GPU/CUDA

```bash
video-analytics gpu-check --json outputs/gpu_check.json
```

## Modes de détection

### A) Mode baseline (sans entraînement custom)

- Utilise un modèle COCO pré-entraîné (ex: `yolov8n.pt`).
- Mapping approximatif implémenté:
  - `vehicule_militaire` <= `truck`, `car`, `bus`, `train`
  - `antenne_satellite` <= `tv`, `remote`, `cell phone`
  - `batiment` <= pas de proxy fiable COCO

Exemple:

```bash
video-analytics analyze \
  --mode baseline \
  --input input.mp4 \
  --output baseline_out.mp4 \
  --weights yolov8n.pt \
  --conf 0.25 \
  --iou 0.45 \
  --device auto
```

Limite importante:
- COCO n'est pas conçu pour ces 3 classes métier; ce mode sert uniquement de point de départ rapide.

### B) Mode custom (recommandé)

- Fine-tuning YOLO sur vos annotations 3 classes.
- Plus fiable et aligné au domaine simulé.

## Pipeline custom minimal

### 1) Extraire des images

```bash
video-analytics extract-frames \
  --input train_source.mp4 \
  --outdir data \
  --fps 2 \
  --dataset-layout \
  --val-ratio 0.2
```

Structure générée:

```text
data/
├── train/
│   ├── images/
│   └── labels/
└── val/
    ├── images/
    └── labels/
```

### 2) Annoter

Option 1: **labelImg** (simple local)
- Ouvrir `data/train/images` puis `data/val/images`.
- Format d'annotation: **YOLO**.
- Produire un `.txt` par image dans `labels/` correspondant.

Option 2: **CVAT**
- Importer les images train/val.
- Annoter en bbox avec 3 labels:
  - `vehicule_militaire`
  - `batiment`
  - `antenne_satellite`
- Exporter en format YOLO.
- Copier les `.txt` dans `data/train/labels` et `data/val/labels`.

Format YOLO attendu par ligne:

```text
<class_id> <x_center_norm> <y_center_norm> <width_norm> <height_norm>
```

### 3) Préparer `data.yaml`

Copier puis adapter:

```bash
cp data/data.yaml.example data/data.yaml
```

Exemple minimal:

```yaml
path: data
train: train/images
val: val/images
names:
  0: vehicule_militaire
  1: batiment
  2: antenne_satellite
```

### 4) Entraîner

```bash
video-analytics train \
  --data data/data.yaml \
  --model yolov8n.pt \
  --epochs 200 \
  --imgsz 640 \
  --device auto \
  --batch 8 \
  --project runs/train \
  --name military3 \
  --overfit
```

Poids finaux:
- `runs/train/military3/weights/best.pt`
- `runs/train/military3/weights/last.pt`

### 5) Inférence vidéo avec le modèle custom

```bash
video-analytics analyze \
  --mode custom \
  --input input.mp4 \
  --output out_custom.mp4 \
  --weights runs/train/military3/weights/best.pt \
  --conf 0.25 \
  --iou 0.45 \
  --device auto \
  --json out_custom.json \
  --batch-size 1
```

## Sorties

- Vidéo annotée avec mêmes dimensions/FPS que la source.
- JSON optionnel:

```json
{
  "frames": [
    {
      "frame_index": 0,
      "detections": [
        {
          "class_name": "vehicule_militaire",
          "confidence": 0.9123,
          "bbox_xyxy": [12.4, 20.1, 130.0, 155.8]
        }
      ]
    }
  ]
}
```

## Performance

- Traitement frame par frame avec option `--batch-size` pour grouper les prédictions.
- Batching utile surtout sur GPU; sur CPU le gain dépend du modèle et de la RAM.
- Valeur sûre: `--batch-size 1`.

## Tests minimaux

Lancer:

```bash
pytest
```

Contenu test:
- Création d'une vidéo dummy.
- Lecture/écriture vidéo via wrappers.
- Dessin bbox + export JSON.
- Extraction de frames.
- Audit dataset + conversion polygones en bbox.

## Dépannage rapide

- `RuntimeError: Impossible d'ouvrir la video`: vérifier chemin/codecs.
- `No module named ultralytics`: réinstaller dépendances dans le venv.
- Si CUDA non détecté: passer `--device cpu` explicitement.
- Lancer `video-analytics gpu-check` pour isoler les problèmes WSL/CUDA/PyTorch.
- Si le dataset est exporté en polygones (lignes > 5 tokens), exécuter `convert-polygons` avant un entraînement `detect`.
- Si `train` et `val` contiennent les mêmes images, les métriques sont trompeuses (data leakage).

## Licence

MIT
