"""Valores de configuración. Los marcados POR_CALIBRAR salen de mediciones reales."""

DEVICE_ID = "M0-01"
MATERIAL = "escama PET transparente"

# Cámara
CAM_WIDTH, CAM_HEIGHT, CAM_FPS = 1280, 720, 30

# Luz blanca: el ESP32 la cambia cada 250 ms. Cuadros a menos de este margen de un cambio se descartan.
LIGHT_PERIOD_MS = 250
LIGHT_GUARD_MS = 60

# Clases de escama (mismas en el etiquetado, el modelo y el lote)
CLASSES = ["PET", "PP", "etiqueta", "color", "PVC", "metal"]

# Gramos por cm² de cada clase. POR_CALIBRAR: pesar 100 escamas de cada clase y dividir entre su área total (NUD-37).
GRAMS_PER_CM2 = {c: None for c in CLASSES}

# Escala de la imagen: cm por pixel a 15 cm. POR_CALIBRAR con una regla en la charola.
CM_PER_PX = None

# Firma UV. POR_CALIBRAR con la prueba del 21 de diciembre (python -m medir.uv_test).
UV_BLUE_RATIO_PET = None
