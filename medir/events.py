"""Eventos del ESP32: una línea JSON por evento, por USB (ver schema/eventos.md).

`SerialSource` lee el ESP32 real. `FakeESP32` imita al ESP32 para trabajar sin piezas: abre el lote,
sube el peso, avisa metal de vez en cuando, cambia la luz cada 250 ms y corta el alimentador en la meta.
Las dos dan diccionarios con `host_t` (milisegundos del reloj de la laptop) para juntarlos con la cámara.
"""
from __future__ import annotations

import json
import random
import time
from typing import Iterator


def now_ms() -> float:
    return time.time() * 1000.0


class SerialSource:
    def __init__(self, port: str, baud: int = 115200):
        import serial  # pyserial
        self.ser = serial.Serial(port, baud, timeout=0.05)

    def send(self, line: str) -> None:
        self.ser.write((line.strip() + "\n").encode())

    def poll(self) -> Iterator[dict]:
        while self.ser.in_waiting:
            raw = self.ser.readline().decode(errors="replace").strip()
            if not raw.startswith("{"):
                continue  # mensajes de arranque del ESP32
            try:
                ev = json.loads(raw)
            except json.JSONDecodeError:
                continue
            ev["host_t"] = now_ms()
            yield ev

    def close(self) -> None:
        self.ser.close()


class FakeESP32:
    """Mismo protocolo que el firmware, generado en la laptop."""

    def __init__(self, lot: str = "L-TEST", target_g: float = 500.0, grams_per_s: float = 25.0, seed: int = 0):
        self.rng = random.Random(seed)
        self.lot, self.target, self.rate = lot, target_g, grams_per_s
        self.t0 = now_ms()
        self.g = 0.0
        self.feeding = False
        self.light_on = False
        self.next_light = self.t0
        self.next_scale = self.t0
        self.pending: list[dict] = []
        self.send(f"open {lot} {target_g}")

    def _ev(self, src: str, **kw) -> dict:
        t = now_ms()
        return {"t": int(t - self.t0), "src": src, "lot": self.lot, **kw, "host_t": t}

    def send(self, line: str) -> None:
        parts = line.split()
        if parts and parts[0] == "open":
            self.lot = parts[1]
            self.target = float(parts[2]) if len(parts) > 2 else self.target
            self.g, self.feeding = 0.0, True
            self.pending.append(self._ev("system", event="lot_open", target_g=self.target))
        elif parts and parts[0] == "close":
            self.feeding = False
            self.pending.append(self._ev("system", event="lot_close"))

    def poll(self) -> Iterator[dict]:
        t = now_ms()
        yield from self.pending
        self.pending = []
        while t >= self.next_light:
            self.light_on = not self.light_on
            self.next_light += 250
            yield self._ev("light", on=self.light_on)
        if t >= self.next_scale:
            self.next_scale = t + 200
            if self.feeding:
                self.g += self.rate * 0.2 * self.rng.uniform(0.6, 1.4)
                if self.g >= self.target:
                    self.feeding = False
                    yield self._ev("system", event="feeder_off", reason="target_reached")
            yield self._ev("scale", g=round(self.g + self.rng.gauss(0, 0.3), 1))
            if self.feeding and self.rng.random() < 0.02:
                yield self._ev("inductive", metal=True)

    def close(self) -> None:
        pass
