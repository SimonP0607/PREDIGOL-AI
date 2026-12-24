# IA-540 · La crónica, contada con las palabras del fútbol

**Estado (24-dic-2026): construido, medido en laboratorio con partidos reales y desplegado apagado desde el 24-dic a las 2:08 a. m. (hora de Colombia). El dueño leyó la muestra ese día y dijo que sí: «sí apruebo ese nuevo formato». IA-547 añade la línea de `FBI_NARRATIVE_VOICE` a la lista de interruptores, con sus palabras y la fecha; se enciende con `predigolctl switch set` en cuanto ese despliegue llega a producción. Sin migración.**

**Cómo se llama ante el dueño:** «la redacción nueva de la crónica». «La voz» se leyó como audio; en el código y en esta guía «voz» es la forma de redactar, nada que se escuche.

Segundo cambio del cuarto eje del dueño: «Redacción más humana, futbolística y atractiva». Sale de sus ejemplos del 23-dic-2026 y de lo medido en producción.

## Qué se midió antes (14 días, 1.246 crónicas del modelo)

| Qué | Resultado |
|---|---|
| Verbos de resultado | «ganó», «perdió» o «empató» en 1 de cada 3 frases; cualquier otro, doce veces menos |
| Cifras | 2,6 por frase; decimales «por partido» en 3 de cada 4 crónicas |
| Tecnicismos | «Goles esperados» en 1 de cada 5 crónicas |
| Cómo empieza | Dos arranques para el 72 % de las crónicas |
| Resultados | Cinco marcadores seguidos, uno por uno |
| Repeticiones | La racha de un equipo, en su párrafo y otra vez en «lo que puede salir mal» |

Nada de eso es falso. Es una lista, no un relato.

## Qué cambia

| | Hoy | Con la voz |
|---|---|---|
| Palabras | «partido», «equipo», «goles», «ganó», «perdió» | También «compromiso», «encuentro», «duelo», «el conjunto», «tantos», «encajar», «venció», «se impuso», «cayó», «firmó tablas» |
| Frases | Sueltas | Enlazadas: «Por su parte», «Además», «En cambio», «Sin embargo» |
| Resultados que cuenta uno por uno | Cinco por equipo | Los tres últimos; los demás van en el balance de los últimos partidos |
| Goles de los últimos partidos | «1,83 goles a favor por partido» | «once tantos a favor y nueve en contra» |
| «Goles esperados» | Los cuenta el modelo, con ese nombre | Los cuenta el código en llano, con su lectura: «X genera más de lo que concede: crea ocasiones para 2,07 goles por partido y permite a sus rivales ocasiones para 1,46, en 10 partidos recientes» |
| Entradilla | Casi siempre «Partido de la…» o «X y Y se enfrentan», a veces con una segunda frase de relleno | Una frase, con tres formas que se reparten por partido: «X recibe a Y», «Y visita a X», «X y Y se miden». Solo dice quién recibe a quién, la competición y la jornada |
| «Lo que puede salir mal» | Repite la racha y las bajas del párrafo del equipo | Solo lo que ningún otro párrafo cuenta: una duda, una noticia solo probable, un rumor |
| Lecturas del modelo | No las hace | Tampoco: cuenta lo que da el dato y para. Las lecturas las pone el código, medidas |
| Fuera de casa | «como visitante» | «como visitante», «fuera de casa», «en su visita al…». Nunca «a domicilio», que en América se lee «en casa» |

## Lo que no cambia

- Los hechos: es la misma historia del partido, con las mismas referencias.
- Las comprobaciones: todas las de la crónica de los lectores, frase por frase y cifra por cifra, más cinco de la voz.
- Lo que escribe el código (la tabla, los rivales, el calendario, «mercados a mirar», lo que falta por saber).
- Nada de «seguro», ni pronóstico, ni cuota.

## Las cinco comprobaciones nuevas

| Qué rechaza | Por qué |
|---|---|
| «Goles esperados», «xG», «puntos por partido» | El lector lee las ocasiones que genera y concede un equipo, no el nombre técnico |
| «Viene de…» o «llega tras…» sobre un resultado que no es el último | Solo se dice del último partido |
| «Goleó» o «goleada» de un partido ganado por menos de tres goles | En la primera prueba el modelo llamó goleada a un 2-0 y a un 4-3 |
| Un juicio sobre el jugador cuyos goles cuenta la frase: «es la referencia en ataque», «la principal amenaza» | El dato da sus goles en unos partidos y nada más. Ni siquiera dice que sea el máximo goleador del equipo (IA-349) |
| Un estadio por su nombre: «en Villa Park», «visita Molineux» | Ningún dato nombra un estadio: es la memoria del modelo, sin comprobar, y falla el día que un club se muda. Se dice «en casa», «en su campo», «en el campo del rival» |

## Por qué las ocasiones las cuenta el código

En la primera prueba de laboratorio el modelo dio como ocasiones generadas las que un equipo concedía. Las cifras eran las correctas y por eso pasaba las comprobaciones. De quién es cada cifra no se deja a un modelo: la frase la escribe el código, con una lectura de umbral fijo (0,25 goles por partido de diferencia entre lo que genera y lo que concede).

## Medido en laboratorio (23-dic-2026, partidos reales de las próximas 72 h, presupuesto de laboratorio)

Los mismos partidos, escritos dos veces por el mismo código: como hoy y con la voz. Las cinco últimas tandas:

| Tanda | Partidos | Como hoy: crónicas aceptadas | Con la voz: crónicas aceptadas | Qué enseñó |
|---|---|---|---|---|
| 1 | 30 | 26 | 29 | Una entradilla contaba cómo llegaba cada equipo, que sus hechos no dan: rechazada dos veces, el partido se quedó sin crónica. Dos crónicas llamaban a un jugador «la referencia en ataque» |
| 2 | 14 | 12 | 14 | Con la regla de la entradilla, ninguna rechazada |
| 3 | 22 | 22 | 22 | Ninguna entradilla de más ni juicio sobre un jugador. «A domicilio» en 7 de 700 frases |
| 4 | 16 | 16 | 16 | Sin «a domicilio». Un estadio por su nombre («visita Molineux»): tres frases de la voz en las cuatro tandas |
| 5, con el código de este PR | 18 | 18 | 17 | Con la voz, ningún estadio, ningún juicio y ninguna entradilla de más (como hoy, un «en Villa Park», que hoy nadie comprueba). La rechazada traía una frase más en inglés que en español en un párrafo, dos veces |

La quinta tanda, frase por frase:

| | Como hoy | Con la voz |
|---|---|---|
| Crónicas sin ninguna frase retirada | 10 de 18 | 16 de 18 |
| Primera respuesta sin nada que corregir | 8 de 18 | 13 de 18 |
| Respuestas con la forma mal | 0 | 0 |
| Llamadas | 30 | 23 |
| «ganó, perdió, empató» (frases) | 37,5 % | 22,6 % |
| Otros verbos de fútbol | 4,9 % | 21,5 % |
| Palabras de fútbol («compromiso», «tantos», «encajar»…) | 5,8 % | 27,1 % |
| Frases enlazadas | 1,3 % | 7,3 % |
| «Goles esperados» o «xG» | 4,5 % de las frases | 0 |
| Decimales «por partido» | 15,2 % de las frases | 0 |
| Cifras por frase | 2,85 | 1,89 |
| Párrafos con cuatro marcadores o más | 33 | 1 |
| Palabras por crónica (mediana) | 561 | 547 |

La voz no pierde crónicas ni cuesta más: en las cinco tandas, 98 de 100 aceptadas (94 de 100 como hoy) con 161 llamadas (180 como hoy).

## Lo que el laboratorio enseñó y no es de este cambio

| Qué | Cuánto | Dónde se arregla |
|---|---|---|
| Una baja con el motivo del proveedor en inglés («jumpers knee») pierde su frase: la comprobación no deja llamar lesión a lo que el dato no llama así | 6 rechazos en 30 partidos, igual en las dos versiones | En el paso de las frases del código (un glosario de motivos) |
| El modelo cita como referencia el nombre de un dato («P:streak_unbeaten») y la frase se retira | 5 de 164 crónicas de las cuatro primeras tandas, en las dos versiones | Igual |
| Las frases del código dentro de los párrafos siguen siendo una lista | Todas las crónicas | Siguiente paso del eje 4 |

## Cómo se enciende (el dueño dijo que sí el 24-dic-2026)

1. IA-547 añade la línea de `FBI_NARRATIVE_VOICE` a `deploy/vps/switches.conf`, con sus palabras y la fecha. Ese despliegue toca `deploy/vps`: hace su propia copia de seguridad y su prueba de restauración antes de entrar.
2. `predigolctl switch set FBI_NARRATIVE_VOICE=on`.
3. Cada partido de las próximas 26 horas se vuelve a escribir una vez, a su turno (como mucho 8 por pasada del trabajo). Mientras tanto se sigue mostrando la crónica de antes. Coste de una vez: unos 0,30 a 0,50 US$.
4. Para volver atrás: `predigolctl switch off FBI_NARRATIVE_VOICE`. Las crónicas escritas con la voz siguen mostrándose hasta que su partido cambie de historia.

## Qué queda del eje 4 después de esto

- La lectura detrás de cada dato en lo que escribe el modelo, con umbrales del código.
- El cierre «qué partido puede esperarse», con su incertidumbre.
- Las frases del código dentro de los párrafos, que siguen siendo una lista.
- La justificación del pick: una frase en la tarjeta y de 4 a 6 en el partido (decisión del dueño del 23-dic-2026).

## Dónde está

- `backend/src/fbi/narrative/job.py`: `VOICE`, `VOICE_STYLE`, `SYSTEM_VOICE`, `V3_VOICE`, `voiced`, `voice_check`, `chances_told`.
- `backend/src/fbi/api/services/reading.py`: `VOICE_SWITCH`, `voice_mode`.
- Pruebas: `backend/tests/unit/test_voice_ia540.py` y, en `backend/tests/integration/test_user_narrative.py`, la del interruptor.
