# IA-304 · «En zona de descenso» solo cuando un dato lo dice (6-dic-2026)

**Qué pasaba.** IA-300 quitó la distancia a una zona del mismo tipo. Al revisar después, una por una, las crónicas v3 que leen los lectores (99 escritas desde las 05:39 UTC del 6-dic), aparecieron dos falsedades de redacción del modelo:

- «Krasnodar y Rubin, con ambos equipos en la zona de descenso», cuando están a 10 y 6 puntos por encima.
- «Getafe y Valencia, con ambos equipos en zona de descenso», junto a «Getafe está a un punto por encima de la zona de descenso».

Las demás frases que lo parecían hablaban de equipos distintos («Fakel, en zona de descenso; el Rostov, 5 puntos por encima»).

**Ahora.** El comprobador de frases, común a la v3 y la v4, solo deja decir que un equipo está «en zona de descenso» (o «in the relegation zone») si la frase cita el hecho `stakes_zone` que pone a ese equipo ahí. «Ambos» o «los dos» exige que ese hecho ponga a los dos equipos. Las negaciones («no está en zona de descenso») no cuentan como afirmación. Una frase que no pasa se pide otra vez y, si sigue mal, se quita: nunca se muestra.

**Qué no cambia.** Las demás frases y los datos de la tabla.
