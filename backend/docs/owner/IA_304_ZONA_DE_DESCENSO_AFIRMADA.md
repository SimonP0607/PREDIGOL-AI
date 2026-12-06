# IA-304 e IA-305 · La zona y la distancia, solo como las dice el dato (6-dic-2026)

**Qué pasaba.** IA-300 quitó la distancia a una zona del mismo tipo. Al revisar después, una por una, las crónicas v3 que leen los lectores (99 escritas desde las 05:39 UTC del 6-dic), aparecieron dos falsedades de redacción del modelo:

- «Krasnodar y Rubin, con ambos equipos en la zona de descenso», cuando están a 10 y 6 puntos por encima.
- «Getafe y Valencia, con ambos equipos en zona de descenso», junto a «Getafe está a un punto por encima de la zona de descenso».

Las demás frases que lo parecían hablaban de equipos distintos («Fakel, en zona de descenso; el Rostov, 5 puntos por encima»).

**Ahora.** El comprobador de frases, común a la v3 y la v4, solo deja decir que un equipo está «en zona de descenso» (o «in the relegation zone») si la frase cita el hecho `stakes_zone` que pone a ese equipo ahí. «Ambos» o «los dos» exige que ese hecho ponga a los dos equipos. Las negaciones («no está en zona de descenso») no cuentan como afirmación. Una frase que no pasa se pide otra vez y, si sigue mal, se quita: nunca se muestra.

**Qué no cambia.** Las demás frases y los datos de la tabla.

## IA-305 · La distancia, en su dirección

En la muestra de la v4 preparada para el dueño (código desplegado, LAB, 6-dic) aparecieron dos crónicas con la cifra correcta y la dirección al revés:

- «Frankfurt está 3 puntos por encima de las plazas internacionales». Es 7.º y está 3 puntos **por debajo** de ellas.
- «Zbrojovka Brno está 4 puntos por debajo de la zona de descenso». Es 10.º y está 4 puntos **por encima** de ella.

En la v3 de lectores pasa con menos frecuencia: 2 de 193 crónicas en 24 h, por ejemplo «el Sudtirol llega cuatro puntos por encima de esa zona».

Ahora la distancia que falta para subir a la zona de arriba (`stakes_gap_up`) nunca puede contarse como «N puntos por encima», y la ventaja sobre la zona de abajo (`stakes_gap_down`) nunca como «N puntos por debajo». Si la misma cifra es a la vez las dos distancias, la frase no se juzga.
