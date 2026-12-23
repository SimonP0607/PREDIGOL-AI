# IA-504, IA-505 e IA-515 · Segundo eje: qué se juega en cada partido

**Estado (23-dic-2026): los pasos 1 a 3 del orden que aprobó el dueño. Sin interruptor, sin migración y sin gasto de Claude: todo lo escribe el código.**

El dueño pidió el 22-dic que la crónica explique con precisión qué se juega cada partido, y que solo publique lo que esté comprobado: «Quiero que Intelligence haga las matemáticas internamente y después traduzca esas conclusiones a lenguaje futbolístico comprensible». Esta guía se amplía con cada paso del eje.

## Qué dice ya la crónica

Las frases de abajo van al final de la entradilla. Las escribe el código, no el modelo: el modelo no recibe esos hechos y no puede cambiarlos.

| Paso | Qué dice | Ejemplo |
|---|---|---|
| 1 (IA-504) | El nombre de la ronda y lo que decide, según el reglamento | «La eliminatoria decide una plaza en la Serie A la próxima temporada.» |
| 2 (IA-505) | En una copa: qué pasa si empatan, qué da ganar y la división de cada equipo | «El partido decide quién juega los cuartos de final; si termina empatado, habrá prórroga y, si hace falta, penaltis.» |
| 3 (IA-515) | Los partidos jugados junto a cada distancia | «Walsall es 7.º, en puestos de playoff de ascenso, a 4 puntos de los puestos de ascenso directo con un partido menos.» |
| 3 (IA-515) | Dos equipos que no han jugado los mismos partidos | «Billericay Town tiene 1 punto menos que Maidstone Utd y ha jugado un partido menos.» |
| 3 (IA-515) | Los partidos que quedan, en la recta final de una fase | «A los dos equipos les quedan 4 partidos en la liga, contando este.» |

## Paso 1 · Rondas con su nombre y lo que deciden (IA-504)

- **El problema.** En una liga, el proveedor llama «Final» al cruce por el ascenso, la permanencia o un cupo. De 15 crónicas de esas eliminatorias (22-nov a 21-dic), 14 contaban una final.
- **Qué hace.** `config/competitions/round_words.yaml` dice, desde los reglamentos, cómo se llama cada eliminatoria y qué decide. Una eliminatoria de una liga sin reglamento no se nombra.
- **En la web.** Campo opcional `round_name` en el partido. La cabecera, el calendario y las páginas de equipo y de competición lo enseñan.

## Paso 2 · Copas (IA-505)

- **Qué pasa si empatan** y qué ronda juega el ganador: `fbi.competitions.tie_rules`, del reglamento.
- **La división de cada equipo:** `fbi.competitions.side_division`, por la liga que juega cerca del partido. Solo se dice cuando no es la misma.
- **Qué da el título:** `round_words.yaml` (`finals`), 28 copas con su fuente, solo para la temporada leída.

## Paso 3 · Partidos de menos y los que quedan (IA-515)

- **El problema.** Una distancia en puntos se contaba como si todos hubieran jugado lo mismo. En 136 de 455 crónicas de liga los dos equipos no habían jugado los mismos partidos, y ninguna lo decía.
- **Junto a cada distancia.** La comparación es siempre con el club que marca esa línea: el último de la zona de arriba, el primero de la de abajo, el líder o el segundo. Son las mismas filas de la tabla de las que sale la distancia (`fbi.ai.context.Stakes.measured`).
- **De los dos equipos.** Solo cuando el que ha jugado menos va por detrás o igualado y, con esos partidos, podría alcanzar al otro: hasta tres puntos por partido de diferencia.
- **Una sola vez.** Si el club que marca la línea es el rival de hoy, lo dice la frase de los dos equipos, que lo nombra. Con el líder o el segundo, lo dice la frase del propio equipo («a 2 puntos del líder con un partido menos»).
- **Los que quedan.** Desde los últimos cinco partidos de cada equipo en su fase y nunca antes de su segunda mitad, con el calendario completo. Con uno solo para los dos sigue la frase de siempre: «Es el último partido de los dos equipos…».
- **«La liga», no «la fase regular».** En una competición que es una sola liga según su reglamento (Premier, Championship, Bundesliga), el «Regular Season» del proveedor se cuenta como «la liga». En la Liga MX, la MLS o Colombia sigue siendo la fase regular.
- **Medido en producción (23-dic, solo lectura):** de 365 partidos de ocho días con tabla, 171 llevarían la nota junto a una distancia y 25 la frase de los dos equipos. Casi todos son de las ligas inglesas, con partidos aplazados por el invierno. Las diferencias: 518 de un partido, 91 de dos, 39 de tres, 7 de cuatro, 9 de cinco y una de siete.

### Dónde está

| Qué | Dónde |
|---|---|
| Filas de las que sale cada distancia | `fbi/ai/context.py` (`Stakes.measured`, `Stakes.games`) |
| Bloque `table_games` del paquete, que solo lee el código | `fbi/ai/packet.py` (`TABLE_GAMES`), `fbi/ai/views.py` (`CODE_BLOCKS`) |
| Hechos de la historia | `fbi/api/services/story.py` (`games_facts`, `played_facts`, `left_facts`) |
| Frases | `fbi/narrative/job.py` (`side_table`, `played_told`, `left_told`, `stage_told`) |
| «La liga» | `fbi/competitions/round_words.py` (`league_itself`) |

### Qué no cambia

- **Ningún modelo recibe el bloque nuevo.** El revisor de picks y el resumen leen el paquete de antes, con el mismo hash: no se paga ninguna revisión de más.
- **La crónica ya escrita no se pide otra vez.** La frase nueva la añade el código en la siguiente vuelta del trabajo.
- **La ficha del partido** no cambia: las frases llegan en la crónica, con referencias que no son hechos de la ficha (`P:table_games.<lado>`, `P:standings.<lado>.played`).

## Lo que falta del eje

Los pasos 4 a 11: lo ya decidido, qué le basta a cada equipo y de quién depende; rival directo dentro de la misma zona; calendario (descanso, carga, rachas de local o visitante, próximo partido y viajes); entrenador y rotaciones probables; rendimiento ante rivales parecidos; importancia del partido; mejores terceros; y la medición de qué aporta cada circunstancia. El detalle, en el documento del proyecto `claude/REVISION_EJE_2_QUE_SE_JUEGA_20261222.md`.
