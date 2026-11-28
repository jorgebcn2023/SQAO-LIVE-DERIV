"""Extracción visual OCR; los candidatos se conservan como VISUAL_RAW y no son OHLC."""
from __future__ import annotations

import io
import re
from typing import Any

MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_BATCH = 12


def extract_image_data(raw: bytes, filename: str = "image") -> dict[str, Any]:
    if not raw:
        raise ValueError("Imagen vacía")
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Imagen supera 12 MB")
    try:
        from PIL import Image
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise RuntimeError("Instala Pillow y rapidocr-onnxruntime") from exc
    image = Image.open(io.BytesIO(raw)).convert("RGB")
    engine = RapidOCR()
    results, _ = engine(image)
    lines, candidates = [], []
    for item in results or []:
        box, text, score = item
        text = str(text)
        lines.append({"text": text, "confidence": float(score), "box": box})
        for match in re.finditer(r"(?<![A-Za-z])[-+]?d[d,]*(?:.d+)?", text):
            token = match.group(0).replace(",", "")
            try:
                candidates.append({"value": float(token), "raw": match.group(0),
                                   "text": text, "confidence": float(score), "box": box})
            except ValueError:
                continue
    joined = " ".join(x["text"] for x in lines)
    tf = next((x for x in ("D1", "H4", "H1", "M15", "M5", "M1")
               if re.search(rf"\b{x}\b", joined, re.I)), None)
    return {"filename": filename, "source": "VISUAL_RAW", "text_lines": lines,
            "numeric_candidates": candidates, "detected_timeframe": tf,
            "ohlc_reconstructed": False, "execution_eligible": False}
