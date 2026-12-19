"""Pruebas extra de las funciones de cálculo (frames, lot, flakes, uv_test, live).

Complementan tests/test_core.py; cubren bordes y los módulos nuevos sin pedir cámara ni ESP32.
"""
from datetime import datetime, timezone, timedelta

import cv2
import numpy as np

from medir.flakes import Flake, best_threshold, measure, segment
from medir.frames import brightness, classify_by_brightness, classify_by_events
from medir.lot import bootstrap_ci, build_lot, canonical, composition, fingerprint
from medir.events import FakeESP32
from medir.uv_test import label_by_split, verdict, main as uv_main
from medir.live import AMBAR, AZUL, color_for


def mkflake(**kw) -> Flake:
    base = dict(id=0, x=0, y=0, w=10, h=10, cx=5.0, cy=5.0, area_px=100,
                brightness=100.0, blue_ratio=0.33, hue=10.0, saturation=50.0)
    base.update(kw)
    return Flake(**base)


# --- flakes ---
def test_best_threshold_both_sides():
    _, acc, side = best_threshold([4, 5, 6], [1, 2, 3])
    assert acc == 1.0 and side == ">"
    _, acc, side = best_threshold([1, 2, 3], [4, 5, 6])
    assert acc == 1.0 and side == "<"


def test_best_threshold_empty():
    assert best_threshold([], []) == (0.0, 0.0, ">")


def test_segment_fixed_threshold_and_measure():
    img = np.zeros((200, 200, 3), np.uint8)
    cv2.rectangle(img, (60, 60), (140, 140), (255, 0, 0), -1)  # azul puro (BGR)
    _, contours = segment(img, min_area=100, thresh=50)
    assert len(contours) == 1
    flake = measure(img, contours)[0]
    assert flake.area_px > 5000
    assert flake.blue_ratio > 0.9  # azul puro: B/(R+G+B) ≈ 1


# --- frames ---
def test_brightness_constant():
    assert brightness(np.full((8, 8, 3), 100, np.uint8)) == 100.0


def test_classify_by_events_no_events_all_discard():
    assert classify_by_events([10, 20, 30], []) == ["discard"] * 3


def test_classify_by_brightness_empty():
    kinds, (lo, hi) = classify_by_brightness([])
    assert kinds == [] and (lo, hi) == (0.0, 0.0)


# --- lot ---
def test_canonical_sorted_no_spaces():
    assert canonical({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


def test_build_lot_shape_and_rounding():
    t = datetime(2027, 1, 18, 12, 42, 0, tzinfo=timezone(timedelta(hours=-6)))
    lot = build_lot("L-9", 512.37, {"PET": 0.98123, "PVC": 0.01877},
                    {"PET": (0.9771, 0.9853)}, {"metal": 1}, {"flakes": 10},
                    {"vision": "yolo-seg-v1"}, closed_at=t)
    assert lot["schema"] == "nudo.lot.v1"
    assert lot["mass_g"] == 512.4
    assert lot["composition"]["PET"] == 0.9812
    assert lot["ci95"]["PET"] == [0.9771, 0.9853]
    assert lot["closed_at"] == "2027-01-18T12:42:00-06:00"
    assert len(fingerprint(lot)) == 64


def test_bootstrap_empty():
    assert bootstrap_ci([], {"PET": 0.04}) == (0.0, 0.0)


def test_composition_empty():
    assert composition({}, {}) == {}


# --- events ---
def test_fake_esp32_close(monkeypatch):
    import medir.events as ev
    monkeypatch.setattr(ev, "now_ms", lambda: 1000.0)
    esp = FakeESP32(lot="L-X", target_g=50)
    esp.send("close")
    seen = list(esp.poll())
    sys_events = [e.get("event") for e in seen if e["src"] == "system"]
    assert "lot_open" in sys_events and "lot_close" in sys_events
    assert esp.close() is None


# --- uv_test ---
def test_label_by_split_vertical_horizontal():
    flakes = [mkflake(cx=10, cy=10), mkflake(cx=90, cy=90)]
    left, right = label_by_split(flakes, (100, 100), "vertical")
    assert len(left) == 1 and left[0].cx == 10 and len(right) == 1
    top, bottom = label_by_split(flakes, (100, 100), "horizontal")
    assert len(top) == 1 and top[0].cy == 10 and len(bottom) == 1


def test_verdict_bands():
    assert "SÍ SIRVE" in verdict(0.96)
    assert "DUDOSO" in verdict(0.90)
    assert "NO ALCANZA" in verdict(0.50)


def test_uv_test_cli_end_to_end(tmp_path, capsys):
    """Corre la herramienta de la prueba UV de punta a punta sobre una foto sintética."""
    rng = np.random.default_rng(1)
    img = np.zeros((400, 800, 3), np.uint8)
    for i in range(12):
        for side, color in ((0, (230, 120, 90)), (400, (90, 170, 190))):
            x, y = side + 40 + (i % 4) * 85, 40 + (i // 4) * 110
            j = rng.integers(-15, 15, 3)
            cv2.circle(img, (int(x + 20), int(y + 20)), 18,
                       tuple(int(c + k) for c, k in zip(color, j)), -1)
    foto = tmp_path / "uv_mezcla.jpg"
    cv2.imwrite(str(foto), img)
    rc = uv_main([str(foto), "--split", "vertical"])
    assert rc == 0
    assert (tmp_path / "uv_mezcla_uv.png").exists()
    assert (tmp_path / "uv_mezcla_uv.csv").exists()
    assert "Mejor separación" in capsys.readouterr().out


# --- live ---
def test_color_for_endpoints():
    assert color_for(0.20) == AMBAR   # blue_ratio bajo → ámbar (no brilla)
    assert color_for(0.60) == AZUL    # blue_ratio alto → azul (brilla como PET)
