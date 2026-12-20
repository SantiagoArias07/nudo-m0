"""Calibrar los números que faltan en config.py, con mediciones reales (NUD-37).

Dos cosas que medir:
  1. CM_PER_PX: cuántos cm mide un pixel a 15 cm. Fotografía una regla (o algo de tamaño
     conocido) en la charola, mide su largo en pixeles con cualquier visor y da --escala.
  2. GRAMS_PER_CM2[clase]: pesa N escamas de una clase, fotografíalas sobre negro, y el
     programa divide la masa entre el área total que segmenta.

Ejemplos:
  python -m medir.calibrate --escala --cm 10 --px 813
  python -m medir.calibrate --clase PET --foto fotos/cal_pet.jpg --masa 12.5 --cm-per-px 0.0123

No escribe config.py: te da el número para que lo pegues tú después de revisarlo.
"""
from __future__ import annotations

import argparse
import sys

import cv2

from .flakes import segment


def cm_per_px_from_length(real_cm: float, pixels: float) -> float:
    if pixels <= 0:
        raise ValueError("los pixeles deben ser > 0")
    return real_cm / pixels


def total_area_px(img, min_area: int = 60) -> tuple[int, int]:
    """Área total (en px) y número de escamas segmentadas sobre fondo negro."""
    _, contours = segment(img, min_area)
    area = int(sum(cv2.contourArea(c) for c in contours))
    return area, len(contours)


def grams_per_cm2(mass_g: float, area_px: float, cm_per_px: float) -> float:
    area_cm2 = area_px * (cm_per_px ** 2)
    if area_cm2 <= 0:
        raise ValueError("el área debe ser > 0; ¿se segmentó algo?")
    return mass_g / area_cm2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--escala", action="store_true", help="modo escala: calcula cm por pixel")
    ap.add_argument("--cm", type=float, help="largo real en cm (modo escala)")
    ap.add_argument("--px", type=float, help="ese largo en pixeles (modo escala)")
    ap.add_argument("--clase", help="clase a calibrar, p. ej. PET")
    ap.add_argument("--foto", help="foto de N escamas de esa clase sobre negro")
    ap.add_argument("--masa", type=float, help="masa pesada de esas escamas, en gramos")
    ap.add_argument("--cm-per-px", type=float, help="cm por pixel (del modo escala)")
    ap.add_argument("--min-area", type=int, default=60)
    a = ap.parse_args(argv)

    if a.escala:
        if a.cm is None or a.px is None:
            ap.error("modo escala: da --cm y --px")
        v = cm_per_px_from_length(a.cm, a.px)
        print(f"CM_PER_PX = {v:.6f}   # {a.cm} cm / {a.px} px")
        print("Pégalo en config.py como CM_PER_PX.")
        return 0

    if a.clase and a.foto and a.masa is not None and a.cm_per_px is not None:
        img = cv2.imread(a.foto)
        if img is None:
            sys.exit(f"No pude abrir {a.foto}")
        area, n = total_area_px(img, a.min_area)
        if n == 0:
            sys.exit("No segmenté ninguna escama. Revisa el fondo negro y --min-area.")
        g = grams_per_cm2(a.masa, area, a.cm_per_px)
        area_cm2 = area * a.cm_per_px ** 2
        print(f"Clase {a.clase}: {n} escamas, área {area_cm2:.2f} cm², masa {a.masa} g")
        print(f"GRAMS_PER_CM2['{a.clase}'] = {g:.4f}")
        print("Pégalo en config.py. Pesa ~100 escamas o más para que sea estable (NUD-37).")
        return 0

    ap.error("usa --escala, o --clase con --foto, --masa y --cm-per-px")


if __name__ == "__main__":
    raise SystemExit(main())
