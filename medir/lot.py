"""Del área de cada clase al porcentaje en masa del lote, con su intervalo, y el JSON que se firma.

El lote cerrado sigue schema/lote.example.json. La huella es SHA-256 del JSON canónico
(llaves ordenadas, sin espacios, UTF-8). El backend de Angel la calcula igual para validar el QR.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone, timedelta

import numpy as np

from .config import DEVICE_ID, MATERIAL

SCHEMA = "nudo.lot.v1"


def composition(areas_cm2: dict[str, float], grams_per_cm2: dict[str, float]) -> dict[str, float]:
    """Fracción en masa por clase. Las clases sin factor calibrado se rechazan para no inventar números."""
    missing = [c for c, a in areas_cm2.items() if a > 0 and not grams_per_cm2.get(c)]
    if missing:
        raise ValueError(f"Faltan gramos por cm² calibrados para: {', '.join(missing)}")
    mass = {c: a * grams_per_cm2[c] for c, a in areas_cm2.items() if a > 0}
    total = sum(mass.values())
    return {c: m / total for c, m in mass.items()} if total else {}


def bootstrap_ci(per_frame: list[dict[str, float]], grams_per_cm2: dict[str, float],
                 cls: str = "PET", n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Intervalo del 95 % para la fracción de `cls`, remuestreando cuadros (cada cuadro: área por clase)."""
    if not per_frame:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    classes = sorted({c for f in per_frame for c in f})
    A = np.array([[f.get(c, 0.0) for c in classes] for f in per_frame])
    g = np.array([grams_per_cm2[c] for c in classes])
    k = classes.index(cls)
    vals = []
    for _ in range(n):
        s = A[rng.integers(0, len(A), len(A))].sum(axis=0) * g
        vals.append(s[k] / s.sum() if s.sum() else 0.0)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return (round(float(lo), 4), round(float(hi), 4))


def build_lot(lot: str, mass_g: float, comp: dict[str, float], ci95: dict[str, tuple[float, float]],
              events: dict[str, int], evidence: dict[str, int], models: dict[str, str],
              closed_at: datetime | None = None) -> dict:
    closed_at = closed_at or datetime.now(timezone(timedelta(hours=-6)))
    return {
        "schema": SCHEMA,
        "lot": lot,
        "device": DEVICE_ID,
        "material": MATERIAL,
        "mass_g": round(mass_g, 1),
        "composition": {c: round(v, 4) for c, v in comp.items()},
        "ci95": {c: [round(a, 4), round(b, 4)] for c, (a, b) in ci95.items()},
        "events": events,
        "evidence": evidence,
        "models": models,
        "closed_at": closed_at.isoformat(timespec="seconds"),
    }


def canonical(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def fingerprint(obj: dict) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()
