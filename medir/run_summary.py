"""Resumen de una corrida: lee events.jsonl y saca el peso final, el metal y los tiempos.

Es la base para cerrar el lote (medir.lot): de aquí salen mass_g, el conteo de metal y los
eventos. La composición por clase necesita el modelo de visión y los factores de calibración
(config.GRAMS_PER_CM2), que se miden después; por eso este módulo no la calcula.

  python -m medir.run_summary runs/20261219-120000
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    out = []
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _first(events: list[dict], pred) -> dict | None:
    return next((e for e in events if pred(e)), None)


def summarize(events: list[dict]) -> dict:
    """Peso final, conteo de metal y tiempos de una corrida (reloj `t` del ESP32, en ms)."""
    opened = _first(events, lambda e: e.get("event") == "lot_open")
    foff = _first(events, lambda e: e.get("event") == "feeder_off")
    scales = [(e["t"], e["g"]) for e in events if e.get("src") == "scale" and "g" in e]

    if foff is not None:
        before = [g for t, g in scales if t <= foff["t"]]
        mass_g = before[-1] if before else (scales[-1][1] if scales else None)
    else:
        mass_g = scales[-1][1] if scales else None

    times = [e["t"] for e in events if "t" in e]
    return {
        "lot": next((e.get("lot") for e in events if e.get("lot") not in (None, "-")), None),
        "target_g": opened.get("target_g") if opened else None,
        "mass_g": mass_g,
        "metal_count": sum(1 for e in events if e.get("src") == "inductive" and e.get("metal")),
        "feeder_off_reason": foff.get("reason") if foff else None,
        "closed": any(e.get("event") == "lot_close" for e in events),
        "n_scale": len(scales),
        "n_light": sum(1 for e in events if e.get("src") == "light"),
        "duration_ms": (max(times) - min(times)) if times else 0,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", help="carpeta de la corrida (runs/<fecha>)")
    a = ap.parse_args(argv)

    path = Path(a.run) / "events.jsonl"
    if not path.exists():
        ap.error(f"no encuentro {path}")
    s = summarize(read_jsonl(path))
    print(f"Lote {s['lot']}  ·  meta {s['target_g']} g  ·  {'cerrado' if s['closed'] else 'abierto'}")
    print(f"  peso final:   {s['mass_g']} g")
    print(f"  metal:        {s['metal_count']} evento(s)")
    print(f"  alimentador:  apagado por '{s['feeder_off_reason']}'" if s["feeder_off_reason"] else "  alimentador:  no se apagó")
    print(f"  cuadros:      {s['n_scale']} pesadas, {s['n_light']} cambios de luz")
    print(f"  duración:     {s['duration_ms'] / 1000:.1f} s")
    print("\nFalta para cerrar el lote: composición por clase (modelo de visión + GRAMS_PER_CM2 calibrados).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
