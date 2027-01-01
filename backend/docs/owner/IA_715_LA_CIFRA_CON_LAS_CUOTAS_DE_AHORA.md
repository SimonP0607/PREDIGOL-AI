# IA-715 · La cifra de la página con las cuotas de ahora, guardada sin enseñarse

**Sexto eje.** La página corrige su modelo con lo que dan las casas en la última captura: unas 72, 48, 24, 12, 6 y 3 horas antes del partido, y después ninguna. Las cuotas se siguen leyendo cada tres horas, cada hora en las seis últimas, y a 30 y 10 minutos del saque.

## Lo medido (IA-713)

Con la regla escrita antes de mirar (`SA-IA713-ULTIMA-HORA`) y cinco semanas de partidos ya jugados, del 27 de noviembre de 2026 al 1 de enero de 2027:

| | Partidos | Milésimas de pérdida por partido, renovada menos la que se vio |
|---|---|---|
| Quién gana y 2,5 goles | 922 | −5,4 [−10,4, −0,4] |
| Solo quién gana | 951 | −4,8 [−8,0, −1,8] |
| Solo 2,5 goles | 922 | −0,7 [−3,2, +1,7] |

Menos es mejor. En 50 de cada 100 partidos algo se movió 1,5 puntos o más después de la última cifra:

| Las casas | Dijo la página | Habría dicho | Pasó |
|---|---|---|---|
| Bajaron | 41,6 % | 38,5 % | 37,1 % |
| Casi quietas | 38,7 % | 38,7 % | 38,8 % |
| Subieron | 45,6 % | 48,7 % | 49,6 % |

## Lo que hace este cambio

Con `FBI_FORECAST_FRESH=shadow`, cada pasada de los pronósticos escribe también la cifra de los partidos de las próximas 24 horas con las cuotas en vigor, cuando son más nuevas que la captura. Es la misma función, el mismo modelo y el mismo calibrador; solo cambia lo que dan las casas. Cada mercado se toma entero, con tres casas o más.

Usted dijo que sí a guardarla el 1 de enero de 2027, a las 5:53 p. m. Se guarda en la misma tabla con otro nombre, `forecast-v1-fresh`. **Ningún lector la ve, y ningún pick ni crónica la usa.** La cifra de la página se escribe antes y aparte: si esto falla, a ella no le pasa nada.

## Cómo se juzga

`SA-IA715-HORA`, registrado antes de encenderla: 400 partidos y 14 días como mínimo, solo con partidos nuevos.

- **Pasa** si en quién gana acierta más de media y el intervalo no llega a +2 milésimas, y los 2,5 goles no empeoran.
- **No pasa** si de media no acierta más: se apaga.
- En otro caso, una sola ampliación a 800 partidos.

```
python -m scripts.ia_fresh_figure progress   # cuántos van, y nada de cómo van
python -m scripts.ia_fresh_figure judge      # el veredicto, con su muestra
```

Pasar no publica nada. Publicarla es decisión del dueño, y sería otro cambio: el interruptor no tiene `on`.

## Encender y apagar

`predigolctl switch set FBI_FORECAST_FRESH=shadow --why "…"`; vuelta atrás, `predigolctl switch off FBI_FORECAST_FRESH`. Lo escrito se queda y nadie lo lee.
