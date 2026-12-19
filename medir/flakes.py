"""Segmentar escamas sobre fondo negro y medir su firma bajo luz UV.

Funciona igual con fotos del celular que con cuadros de la C920. Es el clasificador
de base: antes de entrenar YOLO sirve para la prueba UV y para tener números desde el día uno.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import cv2
import numpy as np


@dataclass
class Flake:
    id: int
    x: int
    y: int
    w: int
    h: int
    cx: float
    cy: float
    area_px: int
    brightness: float      # V medio (0-255)
    blue_ratio: float      # B / (R+G+B): el PET brilla azul o violeta bajo 365 nm
    hue: float             # tono medio de OpenCV (0-179)
    saturation: float

    def to_dict(self) -> dict:
        return asdict(self)


def segment(img: np.ndarray, min_area: int = 60, thresh: int | None = None) -> tuple[np.ndarray, list[np.ndarray]]:
    """Máscara y contornos de las escamas. Fondo oscuro, escamas más claras.

    Con `thresh=None` usa Otsu sobre el canal más brillante, que funciona tanto con luz blanca como con UV.
    """
    chan = img.max(axis=2) if img.ndim == 3 else img
    chan = cv2.GaussianBlur(chan, (5, 5), 0)
    if thresh is None:
        _, mask = cv2.threshold(chan, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        _, mask = cv2.threshold(chan, thresh, 255, cv2.THRESH_BINARY)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours if cv2.contourArea(c) >= min_area]
    return mask, contours


def measure(img: np.ndarray, contours: list[np.ndarray]) -> list[Flake]:
    """Firma de color de cada escama, medida solo dentro de su contorno."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    out: list[Flake] = []
    for i, c in enumerate(sorted(contours, key=lambda c: cv2.boundingRect(c)[:2][::-1])):
        m = np.zeros(img.shape[:2], np.uint8)
        cv2.drawContours(m, [c], -1, 255, -1)
        b, g, r = (float(v) for v in cv2.mean(img, mask=m)[:3])
        h, s, v = (float(x) for x in cv2.mean(hsv, mask=m)[:3])
        x, y, w, hh = cv2.boundingRect(c)
        mo = cv2.moments(c)
        out.append(Flake(
            id=i, x=x, y=y, w=w, h=hh,
            cx=mo["m10"] / mo["m00"] if mo["m00"] else x + w / 2,
            cy=mo["m01"] / mo["m00"] if mo["m00"] else y + hh / 2,
            area_px=int(cv2.contourArea(c)),
            brightness=v, blue_ratio=b / max(r + g + b, 1e-6), hue=h, saturation=s,
        ))
    return out


def best_threshold(a: list[float], b: list[float]) -> tuple[float, float, str]:
    """Mejor umbral de una sola variable para separar dos grupos.

    Regresa (umbral, exactitud, sentido): sentido '>' quiere decir que el grupo a queda arriba del umbral.
    """
    xs = sorted(set(a + b))
    if not xs:
        return 0.0, 0.0, ">"
    cands = [(xs[i] + xs[i + 1]) / 2 for i in range(len(xs) - 1)] or xs
    n = len(a) + len(b)
    best = (cands[0], 0.0, ">")
    for t in cands:
        acc_gt = (sum(v > t for v in a) + sum(v <= t for v in b)) / n
        acc_lt = (sum(v <= t for v in a) + sum(v > t for v in b)) / n
        for acc, side in ((acc_gt, ">"), (acc_lt, "<")):
            if acc > best[1]:
                best = (float(t), float(acc), side)
    return best
