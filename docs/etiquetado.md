# Guía de etiquetado para Roboflow (NUD-27, NUD-31)

Cómo etiquetar los cuadros para entrenar el modelo de visión (YOLO de segmentación, NUD-38).
El objetivo del dataset: **1,500 cuadros blancos y 600 UV por clase**.

## Antes de etiquetar

1. Graba corridas con `medir.record` y separa los cuadros con `medir.dataset`:
   ```bash
   python -m medir.dataset runs/<fecha> --out dataset
   ```
   Quedan en `dataset/white/` y `dataset/uv/`.
2. Sube cada carpeta a un proyecto de Roboflow tipo **Instance Segmentation**.

## Clases (las mismas de `config.py`)

| Clase | Qué es | Cómo se reconoce |
| --- | --- | --- |
| `PET` | la escama buena (botella transparente molida) | oscura y pareja en luz blanca; **brilla azul/violeta en UV** |
| `PP` | polipropileno (tapas) | suele tener color o brillo distinto |
| `etiqueta` | papel o plástico de etiqueta | color, texto, textura de papel |
| `color` | escama de plástico de color | cualquier color fuerte |
| `PVC` | el contaminante clave | se ve como PET en blanco, pero **NO brilla en UV** |
| `metal` | pedazo metálico | el sensor inductivo lo confirma; en imagen, reflejo duro |

## Reglas

- **Dibuja el polígono pegado al borde** de cada escama, no un rectángulo holgado.
- El **PET es el fondo de interés**: etiqueta sobre todo los **contaminantes**. Lo que no marques
  cuenta como PET al convertir área a masa.
- Para distinguir **PET vs PVC transparente** (se ven iguales en blanco), usa el cuadro UV del
  mismo instante: el que **no brilla** es PVC. Por eso guardamos `white/` y `uv/`.
- Una escama tapada por otra no se etiqueta: la máquina solo ve la capa de arriba.
- Etiqueten entre los cuatro y revisen el 100 % (NUD-31).

## Al exportar

- Formato **YOLOv8 segmentation**.
- Split sugerido 80/10/10 (train/val/test).
- **Los 20 lotes de prueba pesados nunca entran al entrenamiento** (son para medir la exactitud,
  NUD-37/NUD-54). Mantén esas fotos en una carpeta aparte.
