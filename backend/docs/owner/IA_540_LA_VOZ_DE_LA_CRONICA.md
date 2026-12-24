# IA-540 · La crónica, contada con las palabras del fútbol

**Estado (23-dic-2026): construido, probado en local y medido en laboratorio con partidos reales. APAGADO: ningún lector lo ve hasta que el dueño lea la muestra y diga que sí. Sin migración. El interruptor `FBI_NARRATIVE_VOICE` no tiene línea todavía: se añade con el sí del dueño.**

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
| Goles de los últimos partidos | «1,83 goles a favor por partido» | «once tantos a favor y siete en contra» |
| «Goles esperados» | Los cuenta el modelo, con ese nombre | Los cuenta el código en llano, con su lectura: «X genera más de lo que concede: crea ocasiones para 1,73 goles por partido y permite a sus rivales ocasiones para 1,23, en 10 partidos recientes» |
| Entradilla | Casi siempre «X recibe a Y» o «X y Y se…», a veces con una segunda frase de relleno | Una frase, con tres formas que se reparten por partido: «X recibe a Y», «Y visita a X», «X y Y se miden» |
| «Lo que puede salir mal» | Repite la racha y las bajas del párrafo del equipo | Solo lo que ningún otro párrafo cuenta: una duda, una noticia solo probable, un rumor |

## Lo que no cambia

- Los hechos: es la misma historia del partido, con las mismas referencias.
- Las comprobaciones: todas las de la crónica de los lectores, frase por frase y cifra por cifra, más tres de la voz.
- Lo que escribe el código (la tabla, los rivales, el calendario, «mercados a mirar», lo que falta por saber).
- Nada de «seguro», ni pronóstico, ni cuota.

## Las tres comprobaciones nuevas

| Qué rechaza | Por qué |
|---|---|
| «Goles esperados», «xG», «puntos por partido» | El lector lee las ocasiones que genera y concede un equipo, no el nombre técnico |
| «Viene de…» o «llega tras…» sobre un resultado que no es el último | Solo se dice del último partido |
| «Goleó» o «goleada» de un partido ganado por menos de tres goles | En la primera prueba el modelo llamó goleada a un 2-0 y a un 4-3 |

## Por qué las ocasiones las cuenta el código

En la primera prueba de laboratorio el modelo dio como ocasiones generadas las que un equipo concedía. Las cifras eran las correctas y por eso pasaba las comprobaciones. De quién es cada cifra no se deja a un modelo: la frase la escribe el código, con una lectura de umbral fijo (0,25 goles por partido de diferencia entre lo que genera y lo que concede).

## Medido en laboratorio (23-dic-2026, partidos reales de las próximas 72 h, presupuesto de laboratorio)

Los mismos partidos, escritos dos veces por el mismo código: como hoy y con la voz.

| | Como hoy | Con la voz |
|---|---|---|
| Partidos (segunda y tercera tanda) | 28 | 28 |
| Crónicas aceptadas | 27 | 28 |
| Respuestas con la forma mal | 0 | 0 |
| Llamadas | 49 | 47 |
| «ganó, perdió, empató» (frases) | 39 % | 22 % |
| Otros verbos de fútbol | 2 % | 26 % |
| Frases enlazadas | 0 % | 8 % |
| Cifras por frase | 2,9 | 1,9 |
| Decimales «por partido» | 12 % de las frases | 0 |
| Párrafos con cuatro marcadores o más | 44 | 9 (ninguno en la tercera tanda) |

La voz no pierde crónicas ni cuesta más.

## Cómo se enciende (cuando el dueño diga que sí)

1. Un PR pequeño añade la línea de `FBI_NARRATIVE_VOICE` a `deploy/vps/switches.conf`, con sus palabras y la fecha.
2. `predigolctl switch set FBI_NARRATIVE_VOICE=on`.
3. Cada partido de las próximas 26 horas se vuelve a escribir una vez, a su turno (como mucho 8 por pasada del trabajo). Mientras tanto se sigue mostrando la crónica de antes. Coste de una vez: unos 0,30 a 0,50 US$.
4. Para volver atrás: `predigolctl switch off FBI_NARRATIVE_VOICE`. Las crónicas escritas con la voz siguen mostrándose hasta que su partido cambie de historia.

## Qué queda del eje 4 después de esto

- La lectura detrás de cada dato en lo que escribe el modelo, con umbrales del código.
- El cierre «qué partido puede esperarse», con su incertidumbre.
- Las frases del código dentro de los párrafos, que siguen siendo una lista.

## Dónde está

- `backend/src/fbi/narrative/job.py`: `VOICE`, `VOICE_STYLE`, `SYSTEM_VOICE`, `V3_VOICE`, `voiced`, `voice_check`, `chances_told`.
- `backend/src/fbi/api/services/reading.py`: `VOICE_SWITCH`, `voice_mode`.
- Pruebas: `backend/tests/unit/test_voice_ia540.py` y, en `backend/tests/integration/test_user_narrative.py`, la del interruptor.
