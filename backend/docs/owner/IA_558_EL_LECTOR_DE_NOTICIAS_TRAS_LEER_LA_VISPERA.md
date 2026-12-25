# IA-558 · El lector de noticias, afinado con lo que escribió la víspera de su primer día

**Estado (25-dic-2026): construido y probado en local. Sin interruptor ni migración. No cambia la instrucción del modelo: todo es código que revisa lo que el modelo escribe.**

Quinto eje del dueño: «Noticias, investigación y fuentes». El lector de noticias (IA-555) se encendió el 25-dic a la 1:12 p. m. Su primera lectura real es la apertura del día del 26. Antes, se pasó en laboratorio por las mismas páginas que producción había leído la víspera para los 7 partidos de Premier del 26, y se leyó cada frase contra su página.

## Lo que se leyó

30 frases en 6 de los 7 partidos. 27 bien y 3 mal: 9 de cada 10, lo mismo que en la muestra que aprobó el dueño.

| Qué se vio | Ejemplo | Qué se hace |
|---|---|---|
| «Boxing Day» contado como «el día de Navidad» | «…si Dan Burn podrá jugar el día de Navidad» (el partido es el 26) | Corregido por código: si la página dice «Boxing Day» y no habla del día 25, la frase dice «el 26 de diciembre» |
| Un cambio de entrenador descartado | El Ipswich, sin entrenador tras separarse de Gary O'Neil | La comprobación de «cambio de banquillo» no conocía «sin entrenador», «separarse de», «rescindió», «dejó de ser», «puso fin», «puesto vacante». Ahora sí |
| Una declaración descartada | «Jakirović se quejó de que… solo les queda Norton-Cuffy» | «Se quejó» cuenta como decir algo |
| Varias cosas de un entrenador, en una sola tarjeta | Emery habló de Lindelöf y de Goretzka: una tarjeta | Cada historia lleva de quién habla (abajo) |
| Dos errores del modelo | Atribuyó a Van Dijk un avance que la página dice de Gravenberch; añadió «cedido» donde la página no lo dice | No se arreglan por código. Son el 1 de cada 10 |

## La historia de una declaración: quién habla y de quién

Una tarjeta del lector es una historia. La historia de una declaración era «quién habla» y, si el modelo lo anotaba, «de quién». El modelo anota muchas veces al propio entrenador como la persona, y entonces todo lo que dijo quedaba en una historia: el lector veía una frase y las demás no.

Ahora la historia lleva de quién habla por su apellido, que es lo que comparten dos medios («Lindelöf», «Victor Lindelöf»). Si el modelo no lo anotó, se toma el primer nombre de la frase que no sea el del entrenador ni el de los dos equipos.

| Medido | Antes | Ahora |
|---|---|---|
| Laboratorio del 25-dic, 1.131 noticias: escondidas detrás de otra de la misma página | 168 (15 de cada 100) | 90 (8 de cada 100) |
| Historias (tarjetas) | 706 | 839 |
| Víspera del 26, 7 partidos de Premier: tarjetas | 24 de 30 frases | 27 de 32 |
| Emery sobre Lindelöf | Dos historias | Una, con tres fuentes: el club, la liga y la BBC |

Lo que sigue junto: dos cosas distintas dichas de la misma persona. Separarlas, o juntar la misma declaración contada con otro nombre delante, es trabajo del banco de noticias (paso 5 del eje).

## Lo que NO cambia

- La instrucción del modelo, su versión (`extract-v5`) y su agente.
- Dónde se ven estas noticias: solo en la pestaña Noticias de cada partido. Siguen fuera del paquete, de las crónicas, de las decisiones y de los picks.
- Las noticias de quién juega y su lector.

## Con estos arreglos, la víspera quedaría así

32 frases (entran el Ipswich sin entrenador y la queja de Jakirović), 27 tarjetas, y «el 26 de diciembre» donde decía «el día de Navidad». En el laboratorio del 25-dic entran además dos cambios de entrenador que se habían descartado (Sivasspor y Mardin 1969 Spor).
