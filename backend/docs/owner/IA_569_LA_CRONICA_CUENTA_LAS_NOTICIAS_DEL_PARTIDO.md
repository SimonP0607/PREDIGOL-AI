# IA-569 · La crónica cuenta las noticias del partido y la baja sin noticia nueva

**Estado (26-dic-2026): hecho en código y probado en local y en laboratorio con partidos reales. El dueño leyó la muestra (`claude/MUESTRA_CRONICA_CON_NOTICIAS_PARA_EL_DUENO_20261226.md`) y dijo sí el 26-dic-2026 («Si claro super importante eso»): se enciende con `FBI_NARRATIVE_NEWS` en cuanto llegue el despliegue. Sin migración. Apagado no lee ni escribe nada nuevo.**

Quinto eje del dueño («Noticias, investigación y fuentes»), paso 7. De su pedido del 24-dic-2026: «…noticias de última hora… y eso es lo que quiero mostrar en Predigol, y que también influya a la hora de hacer las crónicas».

## Qué pasaba

Desde el 25-dic el lector de noticias (IA-555) guarda, de cada partido, lo que dijo un entrenador, un cambio de banquillo o un fichaje, y desde el 26-dic el banco del equipo (IA-561) sabe qué bajas vienen de un partido anterior sin que nadie haya vuelto a hablar del jugador. La crónica no contaba nada de eso: solo ve las noticias de quién juega que lleva el paquete del partido.

## Qué hace

Con el interruptor encendido, **el servidor** añade esas frases a la crónica de lectores. El modelo recibe exactamente lo mismo que antes.

| Dónde | Qué añade |
|---|---|
| Al final de lo que el modelo escribió de cada equipo, antes de las frases del servidor (tabla, calendario) | Hasta dos noticias de ese equipo: la frase que escribió el lector de noticias, la misma de la pestaña Noticias |
| Al final de los riesgos, antes de «lo que PrediGol no tiene» | La baja sin noticia nueva de cada equipo: el día de su última noticia y las convocatorias oficiales que se ha perdido desde entonces |
| Fuentes de la crónica | Los medios de lo añadido |

| Regla | |
|---|---|
| Qué noticias | Confirmadas o probables, de nivel alto, medio o bajo, leídas antes del inicio del partido. Nunca un rumor ni lo «sin efecto» |
| Orden | Nivel alto primero; a igual nivel, la confirmada y luego la más nueva |
| Cuántas | Dos por equipo. La misma persona no sale dos veces por lo mismo (dos medios que cuentan el mismo cambio de entrenador) |
| Cómo se dice | Confirmada: tal cual. Probable: en boca de su medio, «Según X, …», o «…, según X» cuando la frase ya dice quién habló; si la propia frase ya atribuye («Según el diario, …»), tal cual, con su medio en las fuentes. Una probable sin medio no se coloca |
| A qué equipo | El equipo bajo el que se guardó. Un cambio de entrenador o un fichaje cuya frase nombra a uno solo de los dos equipos va con ese equipo, aunque se leyera en la web del rival |
| Sin repetir | Una declaración de nivel medio sobre un jugador del que la crónica ya habla no se añade |
| Palabras | Si la frase, en español o en inglés, trae una palabra que la crónica nunca dice (certeza, consejo, apuesta), un código del sistema o pasa de 360 letras, no se coloca. Tampoco si nombra a Europa en una competición de otra confederación («se marcha a un club europeo», en Colombia): la página esconde entera una crónica que lo hace (IA-262) |
| Baja sin noticia nueva | Solo jugadores que venían convocados (en la mitad o más, o en alguna, de las listas anteriores); solo desde un partido ya jugado; nunca una sanción; dos por equipo. Dice el equipo, el día (el de Colombia) y las convocatorias conocidas; nunca «es baja» ni «en el partido anterior», ni «él» o «ella» (sirve igual en una liga femenina). Cita el primer hecho que lo dijo y nombra a su medio; si solo lo dijo el parte de datos, no nombra a nadie |
| Dónde no | La crónica básica y la v4 no cuentan nada de esto |

Ejemplo real (Rotherham – Rochdale, 26-dic): «Según btfnews.com, Alex Bruce fue cesado tras la derrota del Port Vale. Según rochdaleafc.co.uk, Steve McClaren fue nombrado entrenador interino del Rotherham United el 19 de diciembre tras la salida de Alex Bruce.» Y en riesgos: «Denzel Hall (Rotherham) fue baja por lesión el 19 de diciembre; desde entonces no hay noticia nueva sobre su estado.» Cuando hay varias, la segunda no repite el cierre: «Tampoco hay noticia nueva de Jonas Wind (SC Braga), baja por lesión el 22 de diciembre.»

## Por qué las coloca el servidor y no el modelo

Medido el 26-dic-2026 en pruebas internas, con partidos reales por jugar:

| Camino | Partidos | Resultado |
|---|---|---|
| El modelo las escribe dentro de la crónica | 16 | Contó 5 de 22 noticias (2 de 8 declaraciones, 3 de 9 de entrenador, ningún fichaje); 8 crónicas con frases quitadas frente a 4; 38 llamadas frente a 32; una crónica perdió una frase de bajas reales por pasarse del tope |
| El servidor las coloca | 18 | 41 de 46 colocadas; las otras 5, por el tope de dos por equipo o por no repetir. Ninguna frase rechazada por ellas. El coste de la crónica, el de siempre |

## El inglés

Una frase solo se coloca cuando está en los dos idiomas. El inglés lo hace **una llamada pequeña aparte** (`user-narrative-news-en-v1`, el modelo barato de la crónica), nunca la llamada de la crónica: metidas en la lista de traducciones de la crónica, el modelo tradujo una de cada tres y las contó como si fueran noticias suyas. Aparte, 20 de 20 volvieron y pasaron los controles, a US$0,0001–0,0003 por partido. Cada traducción pasa los controles de siempre (las mismas cifras, sin consejos, sin órdenes) y se guarda con la crónica (`ai.evidence_translations`), así que la siguiente mirada no vuelve a pedirla. Es gasto de la crónica de lectores: su libro y su presupuesto.

## Cuándo aparece una noticia

- Al escribirse la crónica: se traduce lo que falte y se coloca.
- Si la noticia llega después: la crónica que ya se muestra se vuelve a juzgar cuando el partido tiene paquete nuevo; ahí se traduce (una llamada pequeña, 20 por pasada como mucho, dentro del presupuesto de lectores) y la misma crónica se guarda con la frase nueva. No se vuelve a escribir la crónica.
- Si el presupuesto de lectores está agotado o la traducción no pasa los controles, la frase no se coloca y la crónica queda como estaba.
- Tras el inicio del partido no se lee nada nuevo.

## Lo que se comprobó con el código de este cambio

Ocho crónicas de partidos por jugar (26-dic-2026, 11:41 a. m. de Colombia, presupuesto de laboratorio): 27 de 27 bajas sin noticia nueva y 2 de 2 declaraciones colocadas, una sola llamada de traducción (2 de 2 válidas), US$0,0159 las crónicas y US$0,0002 el inglés. Al leerlas salieron cuatro cosas que se corrigieron antes de desplegar: la frase no decía de qué equipo era el jugador, repetía el mismo cierre hasta tres veces seguidas, escribía «Guzzo y Ibrahim» y decía «sobre él» también en una liga femenina.

## Qué no cambia

El texto que escribe el modelo, la identidad de la crónica (una crónica ya escrita no se paga otra vez por esto), los picks, las probabilidades y la pestaña Noticias. La revisión de crónicas tras el partido (IA-022) no cuenta la baja sin noticia nueva ni como acierto ni como fallo: habla de un partido anterior, no de este.

## Límites

- La frase es la del lector de noticias, con sus aciertos y sus fallos (9 de cada 10 en la lectura a mano de IA-555).
- El medio se nombra por su dirección.
- Solo los tres tipos que el lector tiene encendidos: declaración, entrenador y fichaje.
- Las bajas sin noticia nueva se actualizan cuando el partido tiene paquete nuevo.

## Encender y apagar

`predigolctl switch set FBI_NARRATIVE_NEWS=on --why "…"` (su línea, off y on, está en `deploy/vps/switches.conf`); para volver atrás, `predigolctl switch off FBI_NARRATIVE_NEWS`. Las crónicas ya mostradas ganan las frases en la siguiente pasada del trabajo (diez minutos). Apagar las quita igual, en la siguiente pasada.

## Dónde está

`fbi.narrative.job`: `context_news`, `_chosen`, `news_placed`, `carried_told`, `translate_context`, `recheck`; `fbi.api.services.reading.news_mode`; `fbi.ai.outputs` (superficie `narrative-news-en`); `fbi.ai.team_bank` (`Entry.web`: qué medio dijo cada hecho); `fbi.chronicle.review`. Pruebas: `tests/unit/test_narrative_news_ia569.py`, `tests/integration/test_narrative_news_ia569.py`.
