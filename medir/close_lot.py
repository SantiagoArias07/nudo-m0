"""Cerrar el lote: junta la corrida, las detecciones y los factores, y arma el JSON firmado.

Une toda la medición en un JSON que sigue schema/lote.example.json, con su huella SHA-256
(lo que recibe el backend de Angel). Entradas:
  - la corrida grabada (runs/<fecha>/: events.jsonl y frames.csv)
  - las detecciones por cuadro (salen del modelo de visión; formato abajo)
  - los factores GRAMS_PER_CM2 de config.py (se calibran con medir.calibrate / NUD-37)

Como la composición depende del modelo (NUD-38) y de los factores calibrados (NUD-37),
este comando cierra de punta a punta cuando esos dos existen; mientras, avisa qué falta.

Detecciones (JSON interno de la máquina, NO el contrato con Angel):
  {
    "models": {"vision": "yolo-seg-v1", "uv": "umbral-v1"},
    "per_frame": [
      {"frame": "f_000012.jpg",
       "flakes": [{"cls": "PET", "area_px": 5120}, {"cls": "PVC", "area_px": 80}]}
    ]
  }

  python -m medir.close_lot runs/<fecha> --det detecciones.json
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .config import GRAMS_PER_CM2
from .dataset import read_frames_csv
from .lot import bootstrap_ci, build_lot, composition, fingerprint
from .run_summary import read_jsonl, summarize


def per_frame_areas(detections: dict) -> list[dict[str, float]]:
    """Área por clase (en px) en cada cuadro. La escala cm/px se cancela en la fracción."""
    out = []
    for fr in detections.get("per_frame", []):
        areas: dict[str, float] = {}
        for fl in fr.get("flakes", []):
            areas[fl["cls"]] = areas.get(fl["cls"], 0.0) + float(fl["area_px"])
        out.append(areas)
    return out


def class_counts(detections: dict) -> dict[str, int]:
    c: Counter = Counter()
    for fr in detections.get("per_frame", []):
        for fl in fr.get("flakes", []):
            c[fl["cls"]] += 1
    return dict(c)


def total_areas(per_frame: list[dict[str, float]]) -> dict[str, float]:
    tot: dict[str, float] = {}
    for fr in per_frame:
        for cls, a in fr.items():
            tot[cls] = tot.get(cls, 0.0) + a
    return tot


def close(run_dir: Path, detections: dict, grams_per_cm2: dict[str, float], closed_at=None) -> dict:
    """Arma el lote cerrado. Lanza ValueError si falta algún factor GRAMS_PER_CM2."""
    s = summarize(read_jsonl(run_dir / "events.jsonl"))
    frames = read_frames_csv(run_dir)
    n_white = sum(1 for r in frames if r["tipo"] == "white")
    n_uv = sum(1 for r in frames if r["tipo"] == "uv")

    pf = per_frame_areas(detections)
    comp = composition(total_areas(pf), grams_per_cm2)      # lanza si falta un factor
    ci95 = {c: bootstrap_ci(pf, grams_per_cm2, cls=c) for c in comp}

    counts = class_counts(detections)
    events_out = {c: n for c, n in counts.items() if c != "PET"}
    events_out["metal"] = s["metal_count"]
    evidence = {"frames_white": n_white, "frames_uv": n_uv, "flakes": sum(counts.values())}

    return build_lot(s["lot"], s["mass_g"], comp, ci95, events_out, evidence,
                     detections.get("models", {}), closed_at=closed_at)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", help="carpeta de la corrida (runs/<fecha>)")
    ap.add_argument("--det", required=True, help="JSON de detecciones por cuadro")
    ap.add_argument("--out", help="dónde guardar el lote (default: <run>/lote.json)")
    a = ap.parse_args(argv)

    run_dir = Path(a.run)
    detections = json.loads(Path(a.det).read_text())
    try:
        lot = close(run_dir, detections, GRAMS_PER_CM2)
    except ValueError as e:
        print(f"No puedo cerrar el lote todavía: {e}")
        print("Calibra los factores con medir.calibrate (NUD-37) y vuelve a correr.")
        return 1

    out = Path(a.out) if a.out else run_dir / "lote.json"
    out.write_text(json.dumps(lot, ensure_ascii=False, indent=2))
    print(f"Lote cerrado en {out}")
    print(f"huella SHA-256: {fingerprint(lot)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
