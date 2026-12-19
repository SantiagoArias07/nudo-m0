# Prompts para Claude Code

Pega uno a la vez, en orden, dentro de la carpeta del repo.

## 1. Hoy, sin piezas (18–20 dic)

Lee CLAUDE.md. Corre `pytest -q` y arregla lo que falle. Luego corre
`python -m medir.record --cam 0 --fake-esp32 --seconds 10` con la webcam de mi Mac y revisa runs/: que frames.csv
tenga blancos y UV según los eventos de luz. Después agrega `medir/live.py`: ventana en vivo de la cámara con las
escamas detectadas por `flakes.segment` encerradas en un rectángulo y su blue_ratio encima, con la tecla `s` para
guardar el cuadro en fotos/. Prueba con objetos claros sobre algo negro. No cambies schema/.

## 2. Prueba UV (21 dic)

Tomé fotos en cuarto oscuro con la linterna de 365 nm: PET a la izquierda, PVC a la derecha, en fotos/.
Corre `python -m medir.uv_test` sobre cada una, junta los resultados en una tabla y dime si la mejor medida separa
al menos 95 %. Si no, propón qué cambiar (exposición, distancia de las linternas, más escamas) antes de pasar al AS7341.

## 3. Firmware (26–28 dic, con el ESP32 ya conectado)

Lee CLAUDE.md y firmware/m0/m0.ino. Compílalo con PlatformIO para esp32dev y súbelo. Abre el monitor serie y
prueba los comandos: `light blink`, `tare`, `cal 200` con la gramera, `open L-0001 50`. Luego corre
`python -m medir.record --cam 1 --port <puerto>` y confirma que los cuadros se separan por eventos de luz.
