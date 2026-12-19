import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from medir.flakes import best_threshold, measure, segment
from medir.frames import classify_by_brightness, classify_by_events
from medir.lot import bootstrap_ci, build_lot, canonical, composition, fingerprint
from medir.events import FakeESP32


def synthetic_uv(n=12, seed=1):
    """PET azul a la izquierda, PVC amarillento a la derecha, sobre negro."""
    rng = np.random.default_rng(seed)
    img = np.zeros((400, 800, 3), np.uint8)
    for i in range(n):
        for side, color in ((0, (230, 120, 90)), (400, (90, 170, 190))):
            x, y = side + 40 + (i % 4) * 85, 40 + (i // 4) * 110
            jitter = rng.integers(-15, 15, 3)
            cv2.circle(img, (int(x + 20), int(y + 20)), 18, tuple(int(c + j) for c, j in zip(color, jitter)), -1)
    return img


def test_uv_separates_synthetic():
    img = synthetic_uv()
    flakes = measure(img, segment(img)[1])
    pet = [f.blue_ratio for f in flakes if f.cx < 400]
    pvc = [f.blue_ratio for f in flakes if f.cx >= 400]
    assert len(pet) == 12 and len(pvc) == 12
    _, acc, side = best_threshold(pet, pvc)
    assert acc == 1.0 and side == ">"


def test_frames_by_brightness():
    vals = [30, 31, 200, 198, 29, 115, 201, 32]
    kinds, (lo, hi) = classify_by_brightness(vals)
    assert kinds == ["uv", "uv", "white", "white", "uv", "discard", "white", "uv"]


def test_frames_no_contrast_discards_all():
    kinds, _ = classify_by_brightness([100, 101, 99, 100])
    assert set(kinds) == {"discard"}


def test_frames_by_events():
    lights = [(0, True), (250, False), (500, True)]
    kinds = classify_by_events([100, 240, 300, 375, 540, -5], lights, guard_ms=60)
    assert kinds == ["white", "discard", "discard", "uv", "discard", "discard"]


def test_composition_and_missing_factor():
    comp = composition({"PET": 98.0, "PP": 1.0}, {"PET": 0.04, "PP": 0.1})
    assert abs(sum(comp.values()) - 1) < 1e-9 and comp["PET"] > comp["PP"]
    with pytest.raises(ValueError):
        composition({"PET": 1.0, "PVC": 1.0}, {"PET": 0.04})


def test_bootstrap_contains_point_estimate():
    frames = [{"PET": 10.0, "PP": 0.1 * (i % 3)} for i in range(60)]
    lo, hi = bootstrap_ci(frames, {"PET": 0.04, "PP": 0.1})
    point = composition({"PET": 600.0, "PP": 6.0}, {"PET": 0.04, "PP": 0.1})["PET"]
    assert lo <= point <= hi


def test_fingerprint_is_order_independent():
    a = json.loads(Path("schema/lote.example.json").read_text())
    b = dict(reversed(list(a.items())))
    assert fingerprint(a) == fingerprint(b)
    assert canonical(a).startswith(b'{"ci95"')
    lot = build_lot("L-1", 500.04, {"PET": 1.0}, {"PET": (0.99, 1.0)}, {}, {}, {})
    assert lot["mass_g"] == 500.0 and lot["schema"] == "nudo.lot.v1"


def test_fake_esp32_reaches_target(monkeypatch):
    import medir.events as ev
    clock = [0.0]
    monkeypatch.setattr(ev, "now_ms", lambda: clock[0])
    esp = FakeESP32(target_g=50, grams_per_s=50)
    seen = []
    for _ in range(200):
        clock[0] += 50
        seen += list(esp.poll())
    kinds = [e.get("event") for e in seen if e["src"] == "system"]
    assert kinds[0] == "lot_open" and "feeder_off" in kinds
    assert any(e["src"] == "light" for e in seen)
