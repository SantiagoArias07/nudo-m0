# nudo-m0

Firmware del ESP32 y software de medición del prototipo M0 de NÜDO. Contexto completo en `CLAUDE.md`.

## Empezar

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                      # 30 pruebas, todas deben pasar
```

## Lo que ya funciona sin piezas

| Comando | Para qué |
| --- | --- |
| `python -m medir.uv_test foto.jpg --split vertical` | Prueba UV: PET a la izquierda, PVC a la derecha; dice si se separan |
| `python -m medir.live --cam 0` | Ventana en vivo con las escamas y su blue_ratio; `s` guarda a `fotos/` |
| `python -m medir.record --cam 0 --fake-esp32 --seconds 10` | Graba cuadros de la webcam con un ESP32 simulado |
| `python -m medir.run_summary runs/<fecha>` | Peso final, metal y tiempos de una corrida grabada |
| `python -m medir.dataset runs/<fecha> --out dataset` | Separa los cuadros en `white/` y `uv/` para Roboflow |
| `pytest -q` | 30 pruebas de cuadros, lote, huella, escamas y prueba UV |

## Firmware

Abre `firmware/` con PlatformIO (o `firmware/m0/m0.ino` en Arduino IDE con la librería HX711 de Bogdan Necula).
Placa: ESP32 DevKit V1 de 30 pines. Pines en `CLAUDE.md`. Compila limpio para `esp32dev`
(`pio run -d firmware`): RAM 7 %, Flash 23 %.
