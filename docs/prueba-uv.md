# Prueba UV del 21 de diciembre (NUD-77)

**Pregunta:** ¿la luz UV de 365 nm, vista por la C920, separa el PET del PVC al menos al 95 %?
Si sí, seguimos con la caja y el dataset. Si no, se pide el **AS7341** (plan B).

## Material

- Linterna(s) UV de 365 nm con filtro negro, **siempre con los lentes de policarbonato puestos**
  (la UV de 365 nm daña ojos y piel).
- Cartulina negra mate como fondo.
- Escamas cortadas de 5–10 mm: una bolsa de **PET** (botella transparente) y una de **PVC**
  (blíster con el número 3). Al menos 8–10 de cada una.
- La C920 o la cámara del celular. En la Mac, fija foco y exposición con **CameraController**
  antes de tomar las fotos (OpenCV no los fija en macOS).

## Cómo tomar la foto

1. Cuarto **totalmente oscuro**. Solo la linterna UV encendida.
2. Escamas separadas, que no se toquen, sobre la cartulina negra.
3. Dos opciones de encuadre:
   - **Una sola foto:** PET a la izquierda y PVC a la derecha (o PET arriba, PVC abajo).
   - **Dos fotos:** una solo de PET y otra solo de PVC.
4. Misma distancia y misma exposición en todas. Evita reflejos fuertes.
5. Guarda las fotos en `fotos/` (p. ej. `fotos/uv_mezcla.jpg`).

## Cómo correr

```bash
# una sola foto, PET a la izquierda:
python -m medir.uv_test fotos/uv_mezcla.jpg --split vertical
# o PET arriba:
python -m medir.uv_test fotos/uv_mezcla.jpg --split horizontal

# dos fotos:
python -m medir.uv_test --pet fotos/uv_pet.jpg --pvc fotos/uv_pvc.jpg
```

## Cómo leer el resultado

La herramienta imprime una tabla con 4 medidas (`blue_ratio`, `brightness`, `hue`,
`saturation`), su media en PET y en PVC, el mejor umbral y la exactitud de cada una.
Luego da el veredicto según la mejor medida:

| Exactitud | Veredicto |
| --- | --- |
| ≥ 95 % | **SÍ SIRVE** — sigue con la caja y el dataset. |
| 85–95 % | **DUDOSO** — baja la exposición, acerca las linternas, repite con más escamas. |
| < 85 % | **NO ALCANZA** — pide el AS7341 y repite la prueba con él. |

El `blue_ratio` (B / (R+G+B)) es la medida más prometedora: el PET fluoresce azul/violeta
bajo 365 nm y el PVC casi no. Si es la ganadora, su umbral es el candidato para
`config.UV_BLUE_RATIO_PET`.

## Qué subir a NUD-77

- La imagen anotada `_uv.png` y el CSV `_uv.csv` que quedan junto a la foto.
- La tabla impresa (captura o copia) y el veredicto.
- Si el resultado es DUDOSO o NO ALCANZA, una nota de qué se intentó (exposición, distancia,
  número de escamas) antes de decidir el AS7341.
