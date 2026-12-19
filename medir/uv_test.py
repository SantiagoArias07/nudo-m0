"""Prueba del 21 de diciembre: ¿la luz UV de 365 nm separa el PET del PVC?

Toma una foto en cuarto oscuro, con la linterna UV y las escamas sobre cartulina negra:
  - PET de un lado y PVC del otro, y usa --split vertical (PET a la izquierda) u horizontal (PET arriba), o
  - una foto solo de PET y otra solo de PVC, con --pet y --pvc.

Ejemplos:
  python -m medir.uv_test fotos/uv_mezcla.jpg --split vertical
  python -m medir.uv_test --pet fotos/uv_pet.jpg --pvc fotos/uv_pvc.jpg

Guarda junto a cada foto una imagen anotada (_uv.png) y un CSV con cada escama.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

from .flakes import Flake, best_threshold, measure, segment

METRICS = ("blue_ratio", "brightness", "hue", "saturation")


def load(path: str) -> np.ndarray:
    img = cv2.imread(path)
    if img is None:
        sys.exit(f"No pude abrir {path}")
    h, w = img.shape[:2]
    if max(h, w) > 2000:  # fotos de celular: bajar a un tamaño manejable
        s = 2000 / max(h, w)
        img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    return img


def label_by_split(flakes: list[Flake], shape, split: str) -> tuple[list[Flake], list[Flake]]:
    h, w = shape[:2]
    if split == "vertical":
        return [f for f in flakes if f.cx < w / 2], [f for f in flakes if f.cx >= w / 2]
    return [f for f in flakes if f.cy < h / 2], [f for f in flakes if f.cy >= h / 2]


def annotate(img: np.ndarray, flakes: list[Flake], color) -> None:
    for f in flakes:
        cv2.rectangle(img, (f.x, f.y), (f.x + f.w, f.y + f.h), color, 2)
        cv2.putText(img, f"{f.blue_ratio:.2f}", (f.x, max(f.y - 4, 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)


def write_csv(path: Path, rows: list[tuple[str, Flake]]) -> None:
    with path.open("w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["grupo", "id", "area_px", *METRICS])
        for g, f in rows:
            wr.writerow([g, f.id, f.area_px, *(round(getattr(f, m), 4) for m in METRICS)])


def verdict(acc: float) -> str:
    if acc >= 0.95:
        return "SÍ SIRVE: la luz UV separa el PET del PVC. Sigue con la caja y el dataset."
    if acc >= 0.85:
        return "DUDOSO: baja la exposición, acerca las linternas y repite con más escamas."
    return "NO ALCANZA: pide el AS7341 (plan B) y repite la prueba con él."


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("foto", nargs="?", help="foto con PET y PVC juntos")
    ap.add_argument("--split", choices=["vertical", "horizontal"], default="vertical")
    ap.add_argument("--pet", help="foto solo de PET")
    ap.add_argument("--pvc", help="foto solo de PVC")
    ap.add_argument("--min-area", type=int, default=60, help="área mínima de una escama en pixeles")
    a = ap.parse_args(argv)

    if a.pet and a.pvc:
        img_pet, img_pvc = load(a.pet), load(a.pvc)
        pet = measure(img_pet, segment(img_pet, a.min_area)[1])
        pvc = measure(img_pvc, segment(img_pvc, a.min_area)[1])
        outs = [(Path(a.pet), img_pet, pet, (255, 200, 80)), (Path(a.pvc), img_pvc, pvc, (60, 220, 255))]
    elif a.foto:
        img = load(a.foto)
        flakes = measure(img, segment(img, a.min_area)[1])
        pet, pvc = label_by_split(flakes, img.shape, a.split)
        outs = [(Path(a.foto), img, None, None)]
        annotate(img, pet, (255, 200, 80))
        annotate(img, pvc, (60, 220, 255))
    else:
        ap.error("da una foto con --split, o --pet y --pvc")

    if len(pet) < 5 or len(pvc) < 5:
        print(f"Encontré {len(pet)} escamas de PET y {len(pvc)} de PVC: necesito al menos 5 de cada una.")
        print("Revisa que el fondo sea negro, que no haya reflejos y que las escamas no se toquen.")

    print(f"\nEscamas: PET {len(pet)} · PVC {len(pvc)}\n")
    print(f"{'medida':<12}{'PET media':>11}{'PVC media':>11}{'umbral':>10}{'exactitud':>11}")
    best = ("", 0.0)
    for m in METRICS:
        va, vb = [getattr(f, m) for f in pet], [getattr(f, m) for f in pvc]
        if not va or not vb:
            continue
        t, acc, side = best_threshold(va, vb)
        print(f"{m:<12}{np.mean(va):>11.3f}{np.mean(vb):>11.3f}{side + format(t, '.3f'):>10}{acc:>10.0%}")
        if acc > best[1]:
            best = (f"{m} {side} {t:.3f}", acc)
    print(f"\nMejor separación: {best[0]} → {best[1]:.0%}")
    print(verdict(best[1]))

    for path, img, flakes, color in outs:
        if flakes is not None:
            annotate(img, flakes, color)
        cv2.imwrite(str(path.with_name(path.stem + "_uv.png")), img)
    write_csv(outs[0][0].with_name(outs[0][0].stem + "_uv.csv"), [("PET", f) for f in pet] + [("PVC", f) for f in pvc])
    print("\nGuardé la imagen anotada (_uv.png) y el CSV (_uv.csv) junto a la foto. Súbelos a NUD-77.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
