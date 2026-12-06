#!/usr/bin/env python3
"""Create web-sized covers from user-owned project artwork. Requires Pillow."""

import json
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "data" / "covers.local.json"
OUTPUT = ROOT / "assets" / "covers"

try:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
except FileNotFoundError:
    raise SystemExit(
        "Missing data/covers.local.json; create the ignored local mapping with a 'covers' object."
    )
except json.JSONDecodeError as error:
    raise SystemExit(f"Invalid data/covers.local.json: {error}")

COVERS = config.get("covers")
if not isinstance(COVERS, dict) or not COVERS:
    raise SystemExit("data/covers.local.json must contain a non-empty 'covers' object.")
for name, source_text in COVERS.items():
    if not isinstance(name, str) or Path(name).name != name:
        raise SystemExit(f"Cover output must be a plain file name: {name!r}")
    if not isinstance(source_text, str) or not Path(source_text).is_absolute():
        raise SystemExit(f"Cover source must be an absolute path for output: {name}")

OUTPUT.mkdir(parents=True, exist_ok=True)

SIZE = (960, 540)
BACKGROUND = (247, 246, 241)

for name, source_text in COVERS.items():
    source = Path(source_text)
    if not source.is_file():
        raise SystemExit(f"Missing source cover: {source}")
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        contained = ImageOps.contain(image, SIZE, Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", SIZE, BACKGROUND)
        offset = ((SIZE[0] - contained.width) // 2, (SIZE[1] - contained.height) // 2)
        canvas.paste(contained, offset)
        target = OUTPUT / name
        canvas.save(target, "WEBP", quality=84, method=6)
        print(f"{name}: {image.width}x{image.height} -> {target.stat().st_size:,} bytes")
