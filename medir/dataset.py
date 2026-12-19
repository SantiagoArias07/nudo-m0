"""Armar el dataset: separar los cuadros de una o más corridas en carpetas white/ y uv/.

Toma lo que grabó `medir.record` (frames/ + frames.csv) y deja los cuadros ya separados en
<out>/white/ y <out>/uv/, listos para subir a Roboflow. Descarta los 'discard'.

  python -m medir.dataset runs/20261219-120000 --out dataset
  python -m medir.dataset runs/20261219-120000 runs/20261219-130000 --out dataset --every 3
  python -m medir.dataset runs/20261219-120000 --out dataset --link   # enlaces, no copias
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
from pathlib import Path

KINDS = ("white", "uv")


def read_frames_csv(run: Path) -> list[dict]:
    """Filas de frames.csv con la ruta del cuadro resuelta. Vacío si no hay csv."""
    csv_path = run / "frames.csv"
    if not csv_path.exists():
        return []
    rows = []
    with csv_path.open(newline="") as fh:
        for row in csv.DictReader(fh):
            row["path"] = run / "frames" / row["archivo"]
            rows.append(row)
    return rows


def export(runs: list[Path], out: Path, every: int = 1, link: bool = False) -> dict[str, int]:
    """Copia (o enlaza) a <out>/<tipo>/ 1 de cada `every` cuadros de cada clase. Regresa el conteo."""
    for k in KINDS:
        (out / k).mkdir(parents=True, exist_ok=True)
    counts = {k: 0 for k in KINDS}
    seen = {k: 0 for k in KINDS}
    for run in runs:
        for row in read_frames_csv(run):
            kind = row["tipo"]
            if kind not in KINDS:
                continue
            if seen[kind] % every != 0:
                seen[kind] += 1
                continue
            seen[kind] += 1
            src = row["path"]
            if not src.exists():
                print(f"Aviso: falta {src}, lo salto.")
                continue
            dst = out / kind / f"{run.name}_{src.name}"
            if link:
                if dst.exists() or dst.is_symlink():
                    dst.unlink()
                os.symlink(src.resolve(), dst)
            else:
                shutil.copy2(src, dst)
            counts[kind] += 1
    return counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", help="carpetas de corridas (runs/<fecha>)")
    ap.add_argument("--out", default="dataset")
    ap.add_argument("--every", type=int, default=1, help="guardar 1 de cada N cuadros por clase")
    ap.add_argument("--link", action="store_true", help="enlaces simbólicos en vez de copias")
    a = ap.parse_args(argv)

    runs = [Path(r) for r in a.runs]
    missing = [r for r in runs if not r.exists()]
    if missing:
        ap.error("no existen: " + ", ".join(str(m) for m in missing))
    counts = export(runs, Path(a.out), a.every, a.link)
    print(f"Dataset en {a.out}/: {counts['white']} cuadros blancos, {counts['uv']} UV.")
    print("Súbelos a Roboflow, una clase por carpeta. Los 20 lotes pesados NO se usan para entrenar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
