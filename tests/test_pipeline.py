"""Pruebas de calibración (calibrate) y del cierre de lote (close_lot). Sin cámara ni ESP32."""
import csv
import json

import cv2
import numpy as np
import pytest

from medir.calibrate import cm_per_px_from_length, grams_per_cm2, total_area_px
from medir.close_lot import class_counts, close, per_frame_areas, total_areas


# --- calibrate ---
def test_cm_per_px_from_length():
    assert cm_per_px_from_length(10.0, 1000.0) == 0.01
    with pytest.raises(ValueError):
        cm_per_px_from_length(10.0, 0)


def test_grams_per_cm2():
    # 100000 px * (0.01 cm/px)^2 = 10 cm^2 ; 10 g / 10 cm^2 = 1.0 g/cm^2
    assert grams_per_cm2(10.0, 100000, 0.01) == 1.0
    with pytest.raises(ValueError):
        grams_per_cm2(10.0, 0, 0.01)


def test_total_area_px_counts_one_square():
    img = np.zeros((200, 200, 3), np.uint8)
    cv2.rectangle(img, (50, 50), (150, 150), (255, 255, 255), -1)  # 100x100
    area, n = total_area_px(img, min_area=100)
    assert n == 1
    assert 9000 < area < 11000


# --- close_lot ---
DETECTIONS = {
    "models": {"vision": "yolo-seg-v1", "uv": "umbral-v1"},
    "per_frame": [
        {"frame": "f1", "flakes": [{"cls": "PET", "area_px": 1000}, {"cls": "PVC", "area_px": 10}]},
        {"frame": "f2", "flakes": [{"cls": "PET", "area_px": 1200}]},
    ],
}

EVENTS = [
    {"t": 0, "src": "system", "lot": "L-1", "event": "lot_open", "target_g": 100.0},
    {"t": 400, "src": "scale", "lot": "L-1", "g": 40.0},
    {"t": 600, "src": "inductive", "lot": "L-1", "metal": True},
    {"t": 800, "src": "scale", "lot": "L-1", "g": 100.0},
    {"t": 850, "src": "system", "lot": "L-1", "event": "feeder_off", "reason": "target_reached"},
    {"t": 1200, "src": "system", "lot": "L-1", "event": "lot_close"},
]


def make_run(tmp_path):
    run = tmp_path / "run1"
    (run / "frames").mkdir(parents=True)
    (run / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in EVENTS))
    with (run / "frames.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "host_t", "brillo", "tipo", "archivo"])
        for i, tipo in enumerate(["white", "uv", "white", "uv", "white", "discard"], 1):
            w.writerow([i, i * 10.0, 100.0, tipo, f"f_{i:06d}.jpg"])
    return run


def test_per_frame_and_counts():
    pf = per_frame_areas(DETECTIONS)
    assert pf == [{"PET": 1000.0, "PVC": 10.0}, {"PET": 1200.0}]
    assert total_areas(pf) == {"PET": 2200.0, "PVC": 10.0}
    assert class_counts(DETECTIONS) == {"PET": 2, "PVC": 1}


def test_close_builds_valid_signed_lot(tmp_path):
    run = make_run(tmp_path)
    lot = close(run, DETECTIONS, {"PET": 0.04, "PVC": 0.10})
    assert lot["schema"] == "nudo.lot.v1"
    assert lot["lot"] == "L-1"
    assert lot["mass_g"] == 100.0
    assert abs(sum(lot["composition"].values()) - 1.0) < 1e-9
    assert lot["composition"]["PET"] > lot["composition"]["PVC"]
    assert lot["events"] == {"PVC": 1, "metal": 1}           # PET no cuenta como contaminante
    assert lot["evidence"] == {"frames_white": 3, "frames_uv": 2, "flakes": 3}
    assert lot["models"]["vision"] == "yolo-seg-v1"


def test_close_without_factor_raises(tmp_path):
    run = make_run(tmp_path)
    with pytest.raises(ValueError):
        close(run, DETECTIONS, {"PET": 0.04})  # falta PVC
