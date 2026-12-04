# IA-268 · Crónica v5 por párrafos (`user-narrative-v4`)

*Plan de ejecución de la segunda auditoría, requisito C-07 (primera parte). 4-dic-2026. Nace en sombra.*

## Qué pasaba

La crónica que leen los lectores (`user-narrative-v3`) está organizada por equipo: entradilla, un párrafo de cada lado, cara a cara y riesgos, con tres o cuatro frases cada uno. La auditoría la encontró corta y genérica: no ordena lo que un lector pregunta primero (qué se juega, cómo llegan, quién falta, qué dice la prensa, qué puede salir mal) y no cuenta lo que publica la prensa.

## Qué cambia

`fbi.narrative.v4` escribe, **junto a v3 y sin reemplazarla**, una crónica con un plan fijo de párrafos:

| Párrafo | Qué cuenta | Tope de frases |
| --- | --- | --- |
| `context` | qué es el partido y qué se juega cada equipo (con la plaza concreta de IA-267 cuando el paquete la trae) | 1–4 según los hechos de tabla y eliminatoria |
| `form` | cómo llegan: resultados con marcador y rival, rachas, goles, goleador, balance en la sede | 3–6 |
| `availability` | bajas y dudas con la causa del proveedor, y las noticias de bajas y alineaciones | 2–4, solo si hay bajas o noticias de ellas |
| `press` | lo que publicó la prensa del partido (previas, rueda de prensa), siempre atribuido y en paráfrasis | 1–3, solo si hay prensa confirmada o probable |
| `h2h` | los últimos cruces | 2, si los hay |
| `risks` | lo que puede salir mal; rumores y contradicciones llamados por su nombre | 3, si v3 los tendría |
| `closing` | una o dos frases de qué mirar, solo sobre hechos ya contados | 2 |

**Edición básica** (sin párrafo de prensa) cuando no hay prensa que contar; **avanzada** cuando la hay. El contenido guardado lo dice (`content.edition`).

Mismos hechos, mismas noticias, **todas** las comprobaciones de v3 (cada cifra con su referencia, idiomas idénticos, rumores solo en riesgos, sin certeza ni apuesta) y el rescate de IA-264. Se **añaden**: ninguna comilla (paráfrasis hasta la decisión DM-08), toda frase de prensa cita su noticia y dice quién lo dice, la prensa no sale de su párrafo (salvo riesgos), y el cierre no se apoya en noticias ni en un factor descriptivo.

## Interruptor

`FBI_USER_NARRATIVE_VERSION`: `v3` de nacimiento (nada de v4). `shadow`: tras la pasada de v3, el mismo trabajo escribe v4 para los partidos que v3 contó en el último día (hasta 4 por pasada, una vez cada 2 horas por partido, 3 al día como máximo), con el presupuesto de lectores. Los lectores siguen viendo v3; la revisión posterior (`chronicle-review-v1`) y los contadores de la consola cuentan solo v3. Pasar v4 al lector es una activación aparte, después de revisar la muestra.

Coste estimado en sombra: el de v3 por llamada (unos US$ 0,003), como mucho 4 llamadas por pasada.

## Ejemplo (sintético)

```json
{"es": [
  {"key": "context", "sentences": [{"text": "Partido de la Bundesliga, jornada 13: el Bayern, segundo a un punto del líder, pelea por el título y el Paderborn intenta salir del descenso.", "refs": ["P:fixture", "P:stakes.home", "P:stakes.away"]}]},
  {"key": "press", "sentences": [{"text": "Según Kicker, el técnico explicó en rueda de prensa que rotará en defensa.", "refs": ["E:101"]}]},
  {"key": "closing", "sentences": [{"text": "Habrá que ver cómo cubre el Bayern la baja de Upamecano.", "refs": ["P:absences.home.1"]}]}],
 "edition": "advanced"}
```

## Segunda parte (4-dic): hoja de hechos ampliada (C-07, C-12)

v4 añade a la historia dos hechos del paquete, en el párrafo `context` (que pasa a admitir hasta 5 frases):

- `next_match` (`P:schedule.<lado>.next`): el próximo partido de cada equipo, con los días que faltan, el torneo y si juega en casa. El calendario no nombra al rival y v4 tampoco lo hace.
- `referee` (`P:referee`): el árbitro, los partidos que tiene en el registro del proveedor y, solo con al menos 10 partidos con estadísticas, sus tarjetas por partido junto a esa muestra. Es un hecho de la hoja en sombra; mostrar sus tasas al lector sigue esperando a DM-08.

El nombre del árbitro se trata como un nombre (nunca se lee como cifra). v3 no cambia.

## Tras el once (C-09, primera parte)

Cuando el paquete trae el once confirmado, v4 añade el hecho `lineup` de cada equipo (`P:lineups.<lado>`, en `availability`: formación y entrenador, contado como confirmado). Es un hecho nuevo, así que la entrada es nueva. En las 3 horas antes del pitazo, la pasada vuelve a mirar un partido cuyo v4 tenga más de 20 minutos (antes, 2 horas), de modo que el once se cuenta antes del partido. Una entrada ya respondida nunca se paga dos veces y siguen valiendo los 3 intentos al día.

Falta la hora prevista del once en la lectura del lector (es de UX y de la lectura, no de la crónica).

## Vuelta atrás

`FBI_USER_NARRATIVE_VERSION=v3` con el kit; revertir el commit.
