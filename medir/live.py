"""Ventana en vivo de la cámara con las escamas detectadas.

Sirve para probar `flakes.segment`/`measure` con la webcam antes de tener la caja:
pon objetos claros sobre algo negro (o la charola negra) y revisa que los rectángulos
caigan sobre cada escama y que el blue_ratio tenga sentido.

  python -m medir.live --cam 0
  python -m medir.live --cam 1 --min-area 120

Teclas:
  s        guarda el cuadro actual (sin anotar) en fotos/
  + / -    sube o baja el área mínima de una escama
  q / ESC  salir
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

import cv2

from .camera import open_camera
from .flakes import measure, segment

AZUL = (255, 180, 60)    # BGR: brilla como PET bajo UV
AMBAR = (60, 200, 255)   # BGR: no brilla (PVC, PP, fondo)


def color_for(blue_ratio: float) -> tuple[int, int, int]:
    """Color BGR del rectángulo según el blue_ratio (ámbar ↔ azul).

    El umbral real sale de la prueba UV (config.UV_BLUE_RATIO_PET); aquí solo es
    una ayuda visual: por arriba de ~0.5 se ve azul, por abajo de ~0.33 ámbar.
    """
    r = max(0.0, min(1.0, (blue_ratio - 0.33) / 0.17))
    return tuple(int(AMBAR[i] + (AZUL[i] - AMBAR[i]) * r) for i in range(3))


def draw(view, flakes, min_area: int, fps: float) -> None:
    for f in flakes:
        col = color_for(f.blue_ratio)
        cv2.rectangle(view, (f.x, f.y), (f.x + f.w, f.y + f.h), col, 2)
        cv2.putText(view, f"{f.blue_ratio:.2f}", (f.x, max(f.y - 5, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
    hud = f"escamas: {len(flakes)}   area_min: {min_area}   fps: {fps:.0f}"
    cv2.putText(view, hud, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(view, "s: guardar   +/-: area   q/ESC: salir", (10, view.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (210, 210, 210), 1, cv2.LINE_AA)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cam", type=int, default=0)
    ap.add_argument("--exposure", type=float, default=None, help="valor manual (Windows/Linux)")
    ap.add_argument("--min-area", type=int, default=60, help="área mínima de una escama en pixeles")
    ap.add_argument("--out", default="fotos", help="carpeta donde la tecla s guarda los cuadros")
    a = ap.parse_args(argv)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cap = open_camera(a.cam, exposure=a.exposure)
    min_area = a.min_area
    saved = 0
    fps, t_prev = 0.0, time.time()
    print("Ventana en vivo. s: guardar · +/-: área mínima · q/ESC: salir")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("La cámara dejó de mandar cuadros.")
                break
            now = time.time()
            dt = now - t_prev
            t_prev = now
            if dt > 0:
                fps = 0.9 * fps + 0.1 / dt
            flakes = measure(frame, segment(frame, min_area)[1])
            view = frame.copy()
            draw(view, flakes, min_area, fps)
            cv2.imshow("NUDO · escamas en vivo", view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                name = out / f"cam_{datetime.now().strftime('%Y%m%d-%H%M%S')}_{saved:03d}.jpg"
                cv2.imwrite(str(name), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                saved += 1
                print(f"Guardé {name} ({len(flakes)} escamas)")
            elif key in (ord("+"), ord("=")):
                min_area += 20
            elif key in (ord("-"), ord("_")):
                min_area = max(20, min_area - 20)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
    print(f"Listo. Guardé {saved} cuadro(s) en {out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
