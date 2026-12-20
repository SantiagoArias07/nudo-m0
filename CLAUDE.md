# nudo-m0 — máquina de medición de NÜDO (prototipo M0)

Contexto para Claude Code. Léelo completo antes de tocar código.

## Qué es

NÜDO certifica lotes de escama de PET reciclado. El M0 es el prototipo del Hult Prize (regional del Tec, 13 de febrero de 2027):
una banda pasa la escama en una sola capa bajo una caja negra con una cámara; un ESP32 lee la báscula y un sensor de metal,
corta el alimentador a los 500 g y prende y apaga la luz blanca. La laptop junta todo, calcula la composición del lote
y manda un JSON firmado (SHA-256) al backend de Angel, que genera el certificado y el QR.

Este repo es solo la parte de Santiago: firmware del ESP32 y software de medición en Python. El backend y la web son de Angel, en otro repo.

## Hardware (un solo ESP32, el de Santiago)

- Cámara: Logitech C920 a 15 cm de la banda, dentro de una caja negra mate. Lente de policarbonato **transparente** enfrente (nunca amarillo).
- Luz UV: 2 linternas de 365 nm con filtro negro, siempre prendidas.
- Luz blanca: tira COB de 12 V, la prende y apaga el ESP32 cada 250 ms. Así la misma cámara saca cuadros blancos y cuadros UV.
- ESP32 DevKit V1 de 30 pines sobre una base de tornillos (sin soldar), dentro de una caja de control negra.

| Pieza | Pin | Nota |
| --- | --- | --- |
| HX711 DT / SCK | GPIO16 / GPIO17 | celda de 5 kg bajo el bote |
| Sensor inductivo M18 PNP (por optoacoplador PRACTINET) | GPIO27 | nunca 12 V directo al ESP32 |
| MOSFET A: alimentador (motor de 12 V de Fabio) | GPIO26 | se apaga solo al llegar a la meta |
| MOSFET B: tira blanca | GPIO25 | prendida/apagada, sin PWM |

## Software

```
firmware/m0/m0.ino      firmware del ESP32 (Arduino; también platformio.ini)
medir/camera.py         abrir la cámara y fijar foco/exposición donde el sistema lo permita
medir/frames.py         separar cuadros blancos y UV (por eventos de luz o por brillo)
medir/flakes.py         segmentar escamas sobre fondo negro y medir su firma UV
medir/uv_test.py        prueba del 21 de dic: ¿se distingue el PET del PVC con UV?
medir/live.py           ventana en vivo: escamas detectadas con su blue_ratio (probar sin piezas)
medir/events.py         leer el ESP32 por USB (JSON Lines) y un ESP32 falso para trabajar sin piezas
medir/record.py         grabar una corrida: cuadros + eventos en runs/<fecha>/
medir/run_summary.py    leer events.jsonl: peso final, metal y tiempos (base para cerrar el lote)
medir/dataset.py        separar los cuadros de las corridas en white/ y uv/ para Roboflow
medir/lot.py            composición del lote, intervalo por bootstrap, JSON canónico y SHA-256
medir/close_lot.py      cerrar el lote: corrida + detecciones + factores → JSON firmado (NUD-46)
medir/calibrate.py      calibrar CM_PER_PX y GRAMS_PER_CM2 con fotos y masas reales (NUD-37)
schema/                 formato de eventos y del lote cerrado (contrato con Angel)
```

Comandos:

```bash
pip install -e ".[dev]"
pytest -q
python -m medir.uv_test fotos/uv_pet_izq_pvc_der.jpg --split vertical   # prueba UV
python -m medir.live --cam 0                                            # ventana en vivo (probar la segmentación)
python -m medir.record --cam 0 --fake-esp32 --seconds 20               # grabar sin ESP32
python -m medir.record --cam 1 --port /dev/cu.usbserial-0001           # con ESP32 real
python -m medir.run_summary runs/<fecha>                               # peso, metal y tiempos de una corrida
python -m medir.dataset runs/<fecha> --out dataset                     # separar cuadros para Roboflow
```

## Reglas

- Español en mensajes, nombres de clases de escama y documentación; inglés solo en nombres de variables cuando sea más claro.
- No cambies el formato de `schema/` sin avisar: Angel lo usa en el backend. Si cambia, sube `schema` de versión (`nudo.lot.v1` → `v2`).
- El hash se calcula sobre el JSON canónico: llaves ordenadas, `separators=(",", ":")`, UTF-8, sin espacios. Angel hace lo mismo.
- Nada de valores inventados: los factores de gramos por cm² y los umbrales UV salen de calibración (`config.py` dice cuáles faltan).
- Los 20 lotes de prueba pesados nunca se usan para entrenar.
- macOS no deja fijar exposición ni foco de la C920 desde OpenCV. Fíjalos con CameraController (github.com/itaybre/CameraController) o uvc-util antes de grabar; `camera.py` avisa si no pudo.
- Funciones chicas, con pruebas en `tests/` para todo lo que sea cálculo (frames, lot, flakes).

## Estado y siguiente paso

Ver la tarea activa en Linear (proyecto "Regional Hult Prize 2027", espacio nudo). Plan completo: página "Plan de armado de la cabeza".
Guías en docs/: `prueba-uv.md` (prueba del 21) y `etiquetado.md` (dataset para Roboflow).
