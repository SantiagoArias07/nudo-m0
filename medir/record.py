"""Grabar una corrida: cuadros de la cámara + eventos del ESP32 en runs/<fecha>/.

  python -m medir.record --cam 0 --fake-esp32 --seconds 20
  python -m medir.record --cam 1 --port /dev/cu.usbserial-0001 --lot L-0001 --target 500

Salida:
  frames/f_000001.jpg ...   cuadros
  frames.csv                n, host_t, brillo, tipo (white/uv/discard)
  events.jsonl              eventos tal como llegaron, con host_t
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import cv2

from .camera import open_camera
from .events import FakeESP32, SerialSource, now_ms
from .frames import brightness, classify_by_brightness, classify_by_events


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cam", type=int, default=0)
    ap.add_argument("--exposure", type=float, default=None, help="valor manual (Windows/Linux)")
    ap.add_argument("--port", help="puerto del ESP32, p. ej. /dev/cu.usbserial-0001 o COM5")
    ap.add_argument("--fake-esp32", action="store_true", help="sin ESP32: eventos simulados")
    ap.add_argument("--lot", default="L-TEST")
    ap.add_argument("--target", type=float, default=500.0)
    ap.add_argument("--seconds", type=float, default=0, help="0 = hasta que el ESP32 corte el alimentador")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--every", type=int, default=1, help="guardar 1 de cada N cuadros")
    a = ap.parse_args(argv)

    run = Path(a.out) / datetime.now().strftime("%Y%m%d-%H%M%S")
    (run / "frames").mkdir(parents=True)
    src = FakeESP32(a.lot, a.target) if a.fake_esp32 else SerialSource(a.port) if a.port else None
    if isinstance(src, SerialSource):
        src.send("light blink")
        src.send(f"open {a.lot} {a.target}")

    cap = open_camera(a.cam, exposure=a.exposure)
    frames, events, lights = [], [], []
    t_end = time.time() + a.seconds if a.seconds else None
    n = 0
    print(f"Grabando en {run} … Ctrl+C para parar.")
    try:
        with open(run / "events.jsonl", "w") as evf:
            while True:
                ok, frame = cap.read()
                t = now_ms()
                if not ok:
                    print("La cámara dejó de mandar cuadros.")
                    break
                n += 1
                if n % a.every == 0:
                    name = f"f_{n:06d}.jpg"
                    cv2.imwrite(str(run / "frames" / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
                    frames.append((n, t, brightness(frame), name))
                done = False
                for ev in (src.poll() if src else []):
                    evf.write(json.dumps(ev, ensure_ascii=False) + "\n")
                    events.append(ev)
                    if ev.get("src") == "light":
                        lights.append((ev["host_t"], bool(ev["on"])))
                    if ev.get("event") == "feeder_off" and not a.seconds:
                        done = True
                if done or (t_end and time.time() >= t_end):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        if src:
            src.close()

    times = [f[1] for f in frames]
    if lights:
        kinds = classify_by_events(times, lights)
        how = "eventos de luz"
    else:
        kinds, _ = classify_by_brightness([f[2] for f in frames])
        how = "brillo"
    with open(run / "frames.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "host_t", "brillo", "tipo", "archivo"])
        for (k, t, b, name), kind in zip(frames, kinds):
            w.writerow([k, f"{t:.1f}", f"{b:.1f}", kind, name])
    c = {k: kinds.count(k) for k in ("white", "uv", "discard")}
    print(f"{len(frames)} cuadros ({c['white']} blancos, {c['uv']} UV, {c['discard']} descartados, por {how}); {len(events)} eventos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
