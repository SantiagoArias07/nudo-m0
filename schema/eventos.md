# Formato de datos del M0 (nudo.lot.v1)

Contrato entre el ESP32, la laptop de Santiago y el backend de Angel. No se cambia sin subir la versión.

## Eventos del ESP32 (una línea JSON por evento, USB 115200)

`t` son milisegundos desde que prendió el ESP32. La laptop agrega `host_t` (su reloj) al recibir cada línea.

```
{"t":1204,"src":"system","lot":"L-0007","event":"lot_open","target_g":500.0}
{"t":1250,"src":"light","lot":"L-0007","on":true}
{"t":1400,"src":"scale","lot":"L-0007","g":118.9}
{"t":5120,"src":"inductive","lot":"L-0007","metal":true}
{"t":24800,"src":"system","lot":"L-0007","event":"feeder_off","reason":"target_reached"}
{"t":31000,"src":"system","lot":"L-0007","event":"lot_close"}
```

## Lote cerrado (lo recibe el backend)

Ver `lote.example.json`. La huella es SHA-256 del JSON canónico: llaves ordenadas, `separators=(",",":")`, UTF-8,
sin espacios. En JavaScript: ordenar las llaves recursivamente y `JSON.stringify` sin espacios.

| Campo | Qué es |
| --- | --- |
| schema | siempre `nudo.lot.v1` |
| lot, device, material | identificadores |
| mass_g | peso de la báscula al cerrar |
| composition | fracción en masa por clase (suma 1) |
| ci95 | intervalo del 95 % por clase, por bootstrap entre cuadros |
| events | conteos: escamas por clase y eventos de metal |
| evidence | cuadros blancos, cuadros UV y escamas medidas |
| models | versión del modelo de visión y del clasificador UV |
| closed_at | fecha ISO 8601 con zona horaria |
