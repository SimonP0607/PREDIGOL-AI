# IA-683 · Los extremos de cada línea

**Estado (31-dic-2026): escrito, medido y probado. Espera su sí: todavía no está en producción.** Es la segunda parte de la décima pregunta del octavo eje.

## Qué cambia

Antes de decir la probabilidad de una línea, PrediGol la mide en partidos ya jugados: la distancia entre lo dicho y lo ocurrido en promedio, en los últimos 60 días y por tramos (IA-571). Un fallo grande en el tramo más alto se pierde en ese promedio, porque ahí hay pocos partidos.

Ahora se miran también los dos extremos por separado: la décima parte de partidos donde la página dice más y la décima donde dice menos.

| Un extremo falla cuando se cumplen las cuatro | |
|---|---|
| Lo dicho y lo ocurrido se separan | Más de 3 puntos, o de la cuarta parte de lo que se dice si eso es menos |
| No es azar | Pasaría menos de una vez de cada cien |
| Se mantiene | En la mitad más reciente de los partidos vuelve a pasar, hacia el mismo lado y por encima del límite |
| Hay muestra | 300 partidos o más en ese extremo, y otros tantos en el de la mitad reciente |

La regla quedó escrita el 31 de diciembre antes de leer los extremos de las líneas.

**Se corrige antes de quitar.** Si con la corrección de dos números (la de IA-571, ajustada solo con partidos anteriores) los extremos cumplen, ninguna línea de su escalera se sale de los límites y no se dicen peor los partidos, la línea se queda corregida.

## Qué sale

De las 966 líneas que la página dice hoy, 942 pasan. Ninguna que no pasaba entra.

| Familia | Corregidas, y se quedan | Dejan de decirse |
|---|---|---|
| Tiros | 11 del local: 7,5 y 8 en el partido, y de 6,5 a 10,5 en el primer tiempo | 14 del visitante: de 15 a 18,5 en el partido, de 7 a 8 en el primer tiempo y de 9,5 a 10,5 en el segundo |
| Córners | — | 5: hándicap de 8 y de 8,5; más de 2 del visitante; más de 1 del visitante en el primer tiempo; exactamente 6 |
| Tarjetas | — | 5: hándicap de 2 y de 2,5; más de 3,5 del visitante |
| Tiros al arco, faltas | — | — |

Ejemplo: tiros del local en el primer tiempo, más de 7,5. Donde la página más alta la daba decía 63,0 y pasó 68,5 (1.650 partidos). Corregida dice 68,1 y pasa 70,8.

Al corregir una línea se corrige su escalera entera, para que «más de 7» no diga menos que «más de 8»: cambian de cifra las 42 líneas de esas dos escaleras.

La línea que deja de decirse enseña sus cuotas sin nuestra probabilidad, como las que nunca pasaron. Vuelve sola el día que la medida diga que cumple.

## Las líneas de goles

Tienen dos meses de cifras y no llegan a 300 partidos en el extremo de la mitad reciente: todavía no se les pregunta. Hacia el 10 de enero habrá 6.000 partidos y se examinan con la misma regla. «Ambos marcan» lleva además su propia prueba, con partidos nuevos (IA-682).

## Repetir la medida

En el computador del laboratorio, con las historias exportadas: `python -m scripts.ia_reader_lines measure …` (unos cuatro minutos). El resultado de cada línea viaja en `src/fbi/market/reader_lines.json`, ahora también con sus extremos (`tails`).
