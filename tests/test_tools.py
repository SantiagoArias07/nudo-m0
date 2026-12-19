"""Pruebas de las herramientas sobre corridas grabadas (dataset, run_summary). Sin cámara ni ESP32."""
import csv
import json
from pathlib import Path

from medir.dataset import export, read_frames_csv
from medir.run_summary import read_jsonl, summarize


def make_run(tmp_path: Path) -> Path:
    run = tmp_path / "run1"
    (run / "frames").mkdir(parents=True)
    rows = [
        (1, 100.0, 30.0, "uv", "f_000001.jpg"),
        (2, 150.0, 200.0, "white", "f_000002.jpg"),
        (3, 200.0, 31.0, "uv", "f_000003.jpg"),
        (4, 250.0, 198.0, "white", "f_000004.jpg"),
        (5, 300.0, 115.0, "discard", "f_000005.jpg"),
    ]
    for *_, name in rows:
        (run / "frames" / name).write_bytes(b"jpeg")
    with (run / "frames.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "host_t", "brillo", "tipo", "archivo"])
        w.writerows(rows)
    return run


def test_read_frames_csv_missing_returns_empty(tmp_path):
    assert read_frames_csv(tmp_path / "noexiste") == []


def test_export_separates_and_skips_discard(tmp_path):
    run = make_run(tmp_path)
    counts = export([run], tmp_path / "ds")
    assert counts == {"white": 2, "uv": 2}
    assert (tmp_path / "ds" / "white" / "run1_f_000002.jpg").exists()
    assert (tmp_path / "ds" / "uv" / "run1_f_000001.jpg").exists()
    assert not (tmp_path / "ds" / "white" / "run1_f_000005.jpg").exists()


def test_export_every_subsamples_per_class(tmp_path):
    run = make_run(tmp_path)
    counts = export([run], tmp_path / "ds2", every=2)
    assert counts == {"white": 1, "uv": 1}


def test_export_link_makes_symlinks(tmp_path):
    run = make_run(tmp_path)
    export([run], tmp_path / "ds3", link=True)
    assert (tmp_path / "ds3" / "uv" / "run1_f_000001.jpg").is_symlink()


EVENTS = [
    {"t": 0, "src": "system", "lot": "L-1", "event": "lot_open", "target_g": 100.0},
    {"t": 250, "src": "light", "lot": "L-1", "on": True},
    {"t": 400, "src": "scale", "lot": "L-1", "g": 40.0},
    {"t": 500, "src": "light", "lot": "L-1", "on": False},
    {"t": 600, "src": "inductive", "lot": "L-1", "metal": True},
    {"t": 800, "src": "scale", "lot": "L-1", "g": 100.0},
    {"t": 850, "src": "system", "lot": "L-1", "event": "feeder_off", "reason": "target_reached"},
    {"t": 1000, "src": "scale", "lot": "L-1", "g": 101.0},
    {"t": 1200, "src": "system", "lot": "L-1", "event": "lot_close"},
]


def test_summarize_full_run():
    s = summarize(EVENTS)
    assert s["lot"] == "L-1"
    assert s["target_g"] == 100.0
    assert s["mass_g"] == 100.0  # última pesada en/antes del feeder_off (t=800), no la de t=1000
    assert s["metal_count"] == 1
    assert s["feeder_off_reason"] == "target_reached"
    assert s["closed"] is True
    assert s["n_light"] == 2
    assert s["duration_ms"] == 1200


def test_summarize_without_feeder_off_uses_last_scale():
    events = [e for e in EVENTS if e.get("event") != "feeder_off"]
    s = summarize(events)
    assert s["mass_g"] == 101.0
    assert s["feeder_off_reason"] is None


def test_read_jsonl_roundtrip(tmp_path):
    p = tmp_path / "events.jsonl"
    p.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in EVENTS))
    assert read_jsonl(p) == EVENTS
