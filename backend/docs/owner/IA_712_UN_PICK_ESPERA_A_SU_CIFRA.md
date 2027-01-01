# IA-712 · Un pick espera a su cifra

**Séptimo eje.** La página renueva su cifra unas 24, 12, 6 y 3 horas antes del partido, con lo que dan las casas en ese momento. Las cuotas se leen más a menudo: cada tres horas y, en las seis últimas, cada hora. Si entre medias las casas bajan una probabilidad, la cuota sube y la cifra no: parece que paga más de lo justo, y no lo paga.

**Visto el 1 de enero de 2027.** De los 22 primeros picks en que se puede mirar, seis nacieron así. Brighton - Manchester United salió a 1,82 con un 55,7 % y se retiró quince minutos después, cuando la cifra se renovó y dijo 51,8 %. Las casas ya lo habían bajado 3,5 puntos.

## Lo medido

La pregunta y su regla se escribieron antes de mirar (`SA-IA712-CIFRA`). Son las cifras calibradas de la página en 6.200 partidos jugados del 23 de octubre de 2026 al 1 de enero de 2027, cada una con la siguiente del mismo partido.

| Entre una cifra y la siguiente, las casas | Selecciones (partidos) | Decía la de antes | Decía la siguiente | Pasó |
|---|---|---|---|---|
| Bajaron 1,5 puntos o más | 8.479 (3.560) | 46,1 % | 43,3 % | 42,1 % |
| Casi no se movieron | 114.013 (6.186) | 42,0 % | 42,0 % | 42,0 % |
| Subieron 1,5 puntos o más | 8.555 (3.588) | 45,6 % | 48,3 % | 49,3 % |

- La cifra de antes promete 3,9 puntos de más (de 2,9 a 5,0), y lo mismo en las dos mitades de las fechas: 3,7 y 4,1. La siguiente, 1,2 de más (de 0,2 a 2,2).
- Entre lo que un pick podría decir, a la mejor cuota: con las casas bajando, decía 59,7 % y pasó 54,7 % (2.433). Con las casas quietas, 59,6 % y 57,4 % (8.781).

## La regla

Un pick de resultado o de goles no se da mientras las casas hayan bajado su selección **1,5 puntos o más** desde que se hizo la cifra de la página (`catalogue.BEHIND`). Se vuelve a mirar en cada pasada y sale, si sigue pagando lo justo, con la cifra siguiente. La última se hace unas tres horas antes: si las casas bajan después, ese pick ya no sale. Se dice así: «Las casas le bajaron 3,5 puntos desde que se hizo nuestra cifra, y un pick no sale con una cifra atrasada.»

- El hándicap mira lo que bajó la victoria de ese equipo, y cualquier línea de goles, la de 2,5.
- Un pick ya dado no cambia por esto: sigue en pie hasta que la cifra nueva diga algo. Uno retirado no vuelve mientras su cifra sea de antes.
- Los córners, las tarjetas y los tiros (`counts-v1`) siguen igual: su cifra no sale de la misma cuenta.

## La versión nueva

Cambiar la regla es otra versión: `ideas-v2`, con su propio protocolo hacia adelante (`SA-IA712-IDEAS2`), que empieza de cero. Pregunta lo mismo que el primero y con las mismas puertas: 200 picks cerrados, 21 días, que pase lo que se dice y que la cuota tomada valga al cierre lo que se pagó.

Los picks de `ideas-v1` siguen en la página hasta su partido, se liquidan como los demás y quedan contados aparte. Su protocolo (`SA-IA635-IDEAS`) se cierra sin haberse mirado.

## Lo que no hace

- No cambia ninguna cifra de la página, ninguna cuota ni ninguna crónica.
- Ningún lector ve estos picks: siguen solo en la vista del dueño (su novena decisión).

Guiones y salidas: carpeta del séptimo eje de Intelligence (`cifra_vieja/`).
