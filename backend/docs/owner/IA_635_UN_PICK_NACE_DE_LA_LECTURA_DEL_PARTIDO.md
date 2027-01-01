# IA-635 · Un pick nace de la lectura del partido

**Estado (28-dic-2026): construido y probado en local, sin desplegar. Nace apagado (`FBI_PICK_IDEAS=off`). Con `shadow` se guardan los picks sin que nadie los vea; con `on` los ve el dueño en lugar de los de antes. Ningún lector ve un pick en ninguno de los tres.**

Séptimo eje del dueño (28-dic-2026): «el pick tiene que tener todo eso junto… coherencia sobre todo y la justificación… mi preferencia es calidad y argumentos por encima de cuotas elevadas o gran cantidad de selecciones». Aprobó el análisis y sus nueve decisiones ese día: «Sí a las decisiones del eje 7».

## Qué cambia

Antes, el orden era: diferencia con la cuota, después el pick y al final la razón. Ahora es el contrario.

| Paso | Qué hace | Dónde está |
|---|---|---|
| 1 | Lee el partido entero: el mismo expediente con el que se escribe la crónica | `sheet.py` |
| 2 | Cada hecho apunta a un equipo, o a más o menos goles. De ahí salen las ideas | `reasons.py` |
| 3 | De cada idea, un solo mercado y una sola línea; las demás quedan dentro como más prudente o más arriesgada | `choose.py` |
| 4 | La cuota se pregunta de última, como condición | `prices.py`, `choose.py` |
| 5 | El pick se vuelve a mirar hasta que empieza el partido: confirmado, cambiado o retirado | `reviews.py` |
| 6 | Diez respuestas y una justificación de cuatro a seis frases, armadas con datos guardados | `answers.py`, `words.py` |
| 7 | Después del partido: cómo terminó, cuánto valía la cuota al cierre y qué razón se cumplió | `settle.py`, `grade.py` |

Todo vive en `fbi.picks.ideas`. El catálogo de ideas y todos sus números están en `catalogue.py`, con versión (`ideas-v2` desde el 1-ene-2027). Cambiar un número es una versión nueva.

El método de antes sigue corriendo por debajo, sin mostrarse, para poder compararlos con los mismos partidos.

## Las ideas de la primera versión

| Idea | Mercado con que se dice | Si la línea normal paga menos de 1,30 |
|---|---|---|
| Un equipo es superior | Gana ese equipo | Hándicap de −1,5, solo si hay razones para un margen |
| Partido con goles | Más de 2,5 goles, o marcan los dos si las razones hablan de eso | Más de 3,5 |
| Partido de pocos goles | Menos de 2,5 goles, o no marcan los dos | Menos de 1,5 |

Los goles se nombran igual que en la crónica. Para ella «un partido abierto» es el que no tiene un ganador claro, así que el pick no usa esas palabras para otra cosa.

## Qué necesita una idea para ser un pick

| Regla | Cómo se comprueba |
|---|---|
| Dos razones de capas distintas | Capas: formato, qué se juega, cómo llegan, estadísticas, noticias. Dos datos de la misma capa cuentan como uno |
| «Es superior», con algo suyo | Al menos una razón es de ese equipo, o de los dos comparados: que el rival esté mal no lo hace mejor (IA-643, 30-dic, antes del primer pick) |
| Más a favor que en contra | Los mismos hechos se leen para todas las ideas: lo que respalda una va en contra de la contraria |
| Haber buscado | Tres capas o más con algo que mirar |
| Hechos comprobados | Un rumor o una duda nunca son razón; son condición o riesgo |
| Los cruces anteriores acompañan | Se cuentan, pero nunca son una razón por sí solos |
| La cifra de la página, de acuerdo | Gana 45 de cada 100 o más y 10 más que el rival; en goles, más de la mitad |
| La crónica, de acuerdo | Si «Qué puede esperarse» se inclina por lo contrario, no hay pick |
| Liga con estadística | Cinco partidos o más con estadística de los últimos diez de cada equipo |
| Tres casas o más y cuota reciente | Menos de tres horas el último día; menos de doce si falta más |
| La cuota paga lo justo o más | Con la cifra de la página. Si no: «lectura clara, sin pick» |
| La cifra está al día (`ideas-v2`, IA-712) | Las casas no han bajado esa selección 1,5 puntos o más desde que se hizo la cifra. Si han bajado, espera a la siguiente: la cifra se renueva unas 24, 12 y 3 horas antes del partido |
| Nadie clave en duda | Si la idea depende de un arquero o un goleador en duda, espera a la alineación oficial |

Las razones nunca suben la probabilidad. La cifra es la que la página muestra al lado de la cuota (contrato C-14).

### Los tres rangos del dueño

| Cuota | Trato |
|---|---|
| Menos de 1,30 | No sale como pick suelto |
| 1,30 a 2,20 | Prioridad |
| 2,20 a 3,00 | Solo con sus cinco condiciones: un hecho confirmado del partido, ocho partidos de cada equipo, razones de lo que mide ese mercado, algo en contra escrito, y la cifra tres puntos sobre las casas con la cuota 2 % sobre lo justo |
| Más de 3,00 | En estudio: solo lo ve el dueño y alimenta el eje 8 |

### Cuántos

Máximo dos por partido, de familias distintas y nunca opuestos. En portada, los cinco con más respaldo; no hay mínimo diario. El orden es el de las razones, nunca el del valor.

## Un ejemplo

El Marítimo – Braga que el dueño puso de muestra, hecho otra vez con el código y los datos de ese partido:

| Mejor cuota | Resultado |
|---|---|
| 1,72 | «Lectura clara, sin pick: la mejor cuota es 1,72 y lo justo es 1,82» |
| 1,86 | Pick: gana Braga, con cuota mínima de 1,82 |

Es lo mismo que decía el análisis hecho a mano.

## Qué se guarda

Migración `0215`, siete tablas en `intel`. Cinco solo admiten filas nuevas: nada de lo dicho se reescribe.

| Tabla | Qué tiene |
|---|---|
| `pick_readings` | Lo que la lectura dice de cada idea y por qué no hubo pick. Una fila cuando algo cambia |
| `idea_picks` | El pick como se dio, con sus diez respuestas |
| `idea_pick_events` | Cada paso de su vida, con su hora y su motivo |
| `idea_pick_now` | La cifra y la cuota de la última mirada. Se escribe encima |
| `idea_pick_results` | Cómo terminó y cuánto valía la cuota tomada frente a la de cierre |
| `idea_reason_grades` | Qué pasó con cada razón: si el partido terminó hacia donde apuntaba y si el hecho se vio en el partido |
| `pick_looks` | Cuándo se miró cada partido por última vez, para saber a cuál le toca. Se escribe encima y se borra cuando empieza |

Antes de guardar un pick, un control busca cada número de sus frases en sus datos. Si uno no está, el pick no sale.

## Cuándo se mira cada partido

Hay una pasada cada quince minutos (`pick_ideas`). El worker la empieza en un proceso aparte, con menos prioridad (`scripts/pick_ideas.py`): leer un partido es trabajo de procesador y dentro del worker se lo quitaría al directo.

| Partido | Cada cuánto |
|---|---|
| Con un pick dado, o a tres horas o menos | En cada pasada |
| En las últimas 24 horas | Cada hora |
| Hasta 48 horas antes | Cada cuatro horas |

No se da un pick nuevo a menos de 20 minutos del inicio. No se le pide nada al proveedor ni a ningún modelo de lenguaje: no hay gasto nuevo.

## Cómo se cuenta después de mirarlo otra vez

Lo guardado no se reescribe. Cada mirada que encuentra algo es un paso nuevo, con su hora, y dice quién es la novedad:

| Paso | Cómo se lee |
|---|---|
| Alineación oficial | «Confirmado con la alineación oficial: Mario Soto (Puerto Azul) es titular.» |
| Noticia de quién juega | «Confirmado tras una novedad sobre quién juega: Mario Soto (Puerto Azul) está en duda.» |
| Se cae la razón | «Retirado con la alineación oficial: Lucas Prado (Costa Verde) es titular; ya no quedan dos razones de capas distintas.» |
| La cuota | «Retirado: la cuota bajó a 1,58 y lo justo es 1,64.» |
| La página se queda sin cifra, dos miradas seguidas | «Retirado con los datos nuevos: la página ya no da una cifra de esto.» |

La justificación termina con de qué depende el pick. Cuando ya se miró otra vez, esa última frase es la del paso, para que nadie lea «falta la alineación oficial» debajo de la alineación oficial. Con la alineación mirada tampoco se cuentan como pendientes las dudas ni las alineaciones. Si el partido empezó antes de poder mirarlo con ella, se dice.

## Quién lo ve

| `FBI_PICK_IDEAS` | Worker | Vista del dueño | Lector |
|---|---|---|---|
| `off` | Nada | Los picks de antes | Nada |
| `shadow` | Guarda | Los de antes; el contrato C-19 ya responde en la Admin Console | Nada |
| `on` | Guarda | Los nuevos, en «Picks», «Ya empezaron» y «Pick del día» | Nada |

«¿Por qué este pick?» contesta también para los nuevos mientras UX dibuja su ficha: `GET /picks/{id}/explanation` lleva su propia justificación, solo para el dueño y solo con `on`. Como la escribe el código y no una IA, la página no dice «Escrito con IA» debajo.

El contrato para UX es **C-19**: la ficha del pick y el pick al final de la crónica. Los ejemplos están en `tests/fixtures/contracts/intelligence/C-19/`.

| Ruta, solo para el dueño | Qué da |
|---|---|
| `GET /admin/intelligence/idea-picks?hours=48` | Los de las próximas horas y los de las últimas 36 |
| `GET /admin/intelligence/matches/{id}/idea-picks` | Los de un partido, con lo que la lectura dijo de cada idea |
| `GET /admin/intelligence/idea-picks/{id}` | Lo mismo, buscando por el número de un pick, sea del día que sea: así se abre su página |

## Cómo se sabrá si funciona

Protocolo `SA-IA635-IDEAS`, registrado el 28-dic-2026 antes del primer pick. Huella `ab8aaa87…`.

| Qué | Cómo |
|---|---|
| Cuenta | Todo pick dado desde el 30-dic a las 00:00 de Colombia: ganado, perdido, confirmado o retirado |
| Lo que decimos ocurre | Lo acertado menos la cifra dada, con su intervalo |
| La cuota tomada aguanta | La cuota dada frente al último consenso de las casas sin margen |
| Muestra | 200 picks con cierre y 21 días. Si no dice nada, una sola ampliación a 400 |
| Entre medias | Solo se cuenta cuántos van, nunca cómo van |
| Si pasa | No publica nada. Se le presenta al dueño y él decide |

## Usarlo (solo lectura)

```
python -m scripts.ia_pick_ideas dry --hours 48        # lo que daría cada partido ahora mismo
python -m scripts.ia_pick_ideas past --days 14        # lo que habrían dado los ya jugados: simulación, no cuenta para nada
python -m scripts.ia_pick_ideas kept --days 3         # los picks guardados, con su vida y su resultado
python -m scripts.ia_pick_ideas criteria              # con qué se cierra el eje, preguntado a los picks guardados
python -m scripts.ia_pick_ideas progress              # cuántos van del protocolo
python -m scripts.ia_pick_ideas look                  # la mirada registrada; se niega antes de tener su muestra
```

## Para encenderlo

| Paso | Quién |
|---|---|
| Desplegar, con la migración `0215` | Intelligence |
| `dry` y `past` sobre los partidos reales: cuántos salen, cuánto tarda y cómo se leen | Intelligence |
| `predigolctl switch set FBI_PICK_IDEAS shadow` y revisar un día de picks guardados | Intelligence |
| `predigolctl switch set FBI_PICK_IDEAS on`: el tablero del dueño cambia | Intelligence, con las nueve decisiones ya aprobadas |
| Dibujar la ficha y el pick al final de la crónica desde C-19 | UX |
| Que un lector los vea | Solo el dueño, después de revisar la muestra y con 200 picks terminados delante |

Para volver atrás basta con `off`: el tablero vuelve a los picks de antes y lo guardado se queda.

## Lo que falta

| Qué | Cuándo |
|---|---|
| Medirlo con partidos reales: cuántos picks da al día y cuánto tarda una pasada. Hoy solo está probado con partidos armados para las pruebas | Al volver el servidor |
| Encender los córners, las tarjetas y los tiros en evaluación (séptima decisión): construidos en IA-636, con su propio interruptor | 10-ene |
| La muestra para el dueño, en Excel y artefacto | 8-ene |
| Goles por equipo, empate no apuesta y mitades: su cifra existe, su calibración no está firmada | Al firmarse |
| Saber quién está a una amarilla de la suspensión | Sin fecha: hoy no se calcula |
