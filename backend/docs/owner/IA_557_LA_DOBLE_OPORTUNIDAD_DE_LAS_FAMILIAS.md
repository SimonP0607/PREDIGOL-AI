# IA-557 · La doble oportunidad de córners, tarjetas y mitades, a su valor entero

**Estado (25-dic-2026): construido, probado en local y medido con las filas reales de 30 días. Sin interruptor ni migración. Ningún lector ve estas cifras; no cambia ningún pick.**

Sexto eje del dueño: «Analizar todos los mercados y líneas posibles». Es el primer paso del orden que aprobó el 25-dic-2026 («APRUEBO TODO Y EMPEZAR BIEN»): el defecto que encontró la revisión del eje.

## Qué pasaba

Una doble oportunidad son dos resultados de tres: «1X» es local o empate, «12» es local o visitante, «X2» es empate o visitante. Las tres se pisan, así que sus probabilidades suman 200 %, nunca 100 %.

Las familias (córners, tarjetas amarillas y goles de cada mitad) guardaban las tres después de pasarlas por la función que ajusta un mercado para que sume 100 %. Resultado: cada doble oportunidad quedó guardada a la mitad de su valor.

Medido en producción el 25-dic-2026, 30 días de pronósticos guardados contra lo que pasó:

| Mercado | Opción | Decía | Ocurrió |
|---|---|---|---|
| Córners, doble oportunidad | 12 | 44,9 % | 91,6 % |
| Córners, doble oportunidad | 1X | 31,6 % | 62,2 % |
| Córners, doble oportunidad | X2 | 23,5 % | 46,2 % |
| Primera mitad, doble oportunidad | 1X | 37,1 % | 72,9 % |
| Segunda mitad, doble oportunidad | 1X | 35,9 % | 70,5 % |
| Amarillas, doble oportunidad | 12 | 39,9 % | 76,0 % |

## A quién le llegaba

| Quién | ¿Lo leía? |
|---|---|
| Un lector de PrediGol | No. Ninguna doble oportunidad de las familias está entre las líneas firmadas |
| Un pick | No. Las decisiones en sombra de las familias solo miran mercados cuyas opciones se excluyen |
| Las probabilidades por mercado del Centro del partido | No la usaban: desde el 19-nov calculan la doble oportunidad sumando los dos resultados del mismo modelo |
| La vista previa de administración | Sí: mostraba la mitad, y la «cuota justa» al doble |
| El marcador de las familias y las mediciones del eje 6 | Sí: por eso se vio |
| El paquete de los agentes en sombra | Sí |

## Qué se hizo

- `fbi/families/rows.py`: la doble oportunidad se escribe como la suma de sus dos resultados, tal como los da el mercado a tres del mismo partido. Las tres suman 200 % y nada las ajusta.
- `fbi/market/coherence.py`: la regla que ya decía «las tres suman 2» ahora sabe leer un juego guardado a la mitad: si las tres suman 100 %, lo que se dijo antes del ajuste es exactamente el doble.
- `fbi/families/score.py` (el marcador): los partidos de antes se califican con lo que se dijo, no con la mitad.
- `fbi/api/services/forecast.py` (la vista previa): un partido de antes muestra lo que se dijo y su cuota justa.

La tabla de pronósticos solo admite filas nuevas: las de antes se quedan como se escribieron, y quien las lee las lee enteras. En la primera pasada de las familias después de desplegar, cada partido por jugar recibe su doble oportunidad entera.

## Lo medido con el arreglo (25-dic-2026, 3:07 p. m. de Colombia; solo lectura, este código sobre producción)

30 días (277.438 filas guardadas), leídos enteros. «Decía» es la medida de la mañana, con una ventana cuatro horas anterior (278.808 filas):

| Mercado | Opción | Decía | Ahora se lee | Ocurrió |
|---|---|---|---|---|
| Córners, doble oportunidad | 12 | 44,9 % | 89,8 % | 91,7 % |
| Córners, doble oportunidad | 1X | 31,6 % | 63,2 % | 62,3 % |
| Córners, doble oportunidad | X2 | 23,5 % | 47,0 % | 46,0 % |
| Primera mitad, doble oportunidad | 1X | 37,1 % | 74,1 % | 72,9 % |
| Segunda mitad, doble oportunidad | 1X | 35,9 % | 71,7 % | 70,7 % |
| Amarillas, doble oportunidad | 12 | 39,9 % | 79,8 % | 76,0 % |

El defecto arrastraba la nota de tres de las cuatro familias. Ganancia por fila frente a la mejor constante, y distancia de calibración:

| Familia | Antes | Ahora |
|---|---|---|
| Córners | −0,0037 · 3,5 puntos | +0,0229 · 0,3 puntos |
| Goles por mitad | −0,0147 · 3,7 puntos | +0,0083 · 0,5 puntos |
| Amarillas | −0,0179 · 5,1 puntos | +0,0174 · 1,3 puntos |
| Tarjetas (no tiene doble oportunidad) | +0,0262 · 1,3 puntos | +0,0263 · 1,3 puntos |

Es la nota contra lo que pasó, no contra el mercado. La comparación con el mercado nunca incluyó la doble oportunidad: lo que dijo la revisión del eje 6 sobre las familias frente a las casas no cambia.

## Lo que NO cambia

- Ningún otro mercado de las familias: todos siguen sumando 100 %.
- El paquete de un partido ya construido para los agentes en sombra: lee lo guardado a su hora, y la auditoría nocturna lo compara con eso. Los paquetes nuevos leen las filas nuevas.
- Lo que ve un lector, los picks y las decisiones.

## Para qué sirve en el eje 6

El dueño pidió una cuota propia para los mercados que nuestras casas no traen. La «cuota justa» de la vista previa es esa cuenta (1 dividido por la probabilidad): con la mitad de la probabilidad salía el doble de cuota. Antes de enseñar una cuota propia en la ficha de cada mercado, esta tenía que estar bien.
