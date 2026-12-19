"""Separar cuadros con luz blanca y cuadros con luz UV.

Dos formas, de la más confiable a la de respaldo:
1. Por eventos: el ESP32 avisa cada cambio de la tira ({"src":"light","on":true}). Un cuadro es "white" si la
   tira estaba prendida, "uv" si estaba apagada, y se descarta si cae a menos de LIGHT_GUARD_MS de un cambio.
2. Por brillo: con exposición fija, los cuadros blancos son mucho más brillantes. Se agrupan en dos con k-medias
   y se descartan los que quedan en medio (cuadros tomados justo durante el cambio).
"""
from __future__ import annotations

import bisect

import numpy as np

from .config import LIGHT_GUARD_MS


def brightness(frame: np.ndarray, step: int = 4) -> float:
    """Brillo medio, submuestreado para que sea rápido."""
    return float(frame[::step, ::step].mean())


def classify_by_events(frame_times_ms: list[float], light_events: list[tuple[float, bool]],
                       guard_ms: float = LIGHT_GUARD_MS) -> list[str]:
    """`light_events`: lista de (t_ms, prendida) en el mismo reloj que los cuadros, ordenada por tiempo."""
    times = [t for t, _ in light_events]
    out = []
    for t in frame_times_ms:
        i = bisect.bisect_right(times, t) - 1
        if i < 0:
            out.append("discard")
            continue
        near_prev = t - times[i] < guard_ms
        near_next = i + 1 < len(times) and times[i + 1] - t < guard_ms
        out.append("discard" if near_prev or near_next else ("white" if light_events[i][1] else "uv"))
    return out


def classify_by_brightness(values: list[float], margin: float = 0.25, iters: int = 20) -> tuple[list[str], tuple[float, float]]:
    """k-medias de 2 grupos sobre el brillo. Descarta lo que cae en la franja central (margin = fracción de la distancia)."""
    v = np.asarray(values, float)
    if len(v) == 0:
        return [], (0.0, 0.0)
    lo, hi = float(np.percentile(v, 10)), float(np.percentile(v, 90))
    for _ in range(iters):
        mid = (lo + hi) / 2
        a, b = v[v <= mid], v[v > mid]
        if len(a) == 0 or len(b) == 0:
            break
        lo, hi = float(a.mean()), float(b.mean())
    if hi - lo < 8:  # casi no hay diferencia: la exposición no está fija o la tira no prende
        return ["discard"] * len(v), (lo, hi)
    d = hi - lo
    low_cut, high_cut = lo + d * margin, hi - d * margin
    kinds = ["uv" if x <= low_cut else "white" if x >= high_cut else "discard" for x in v]
    return kinds, (lo, hi)
