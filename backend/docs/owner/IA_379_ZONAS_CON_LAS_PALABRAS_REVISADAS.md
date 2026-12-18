# IA-379 · Una revisión vale para las palabras que leyó

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.** Es el punto 1.3 del frente 1 del plan integrado («alarma cuando el proveedor cambia rondas o descripciones»), para las descripciones.

## Qué pasaba

Desde IA-375 una temporada cuenta sus zonas solo si alguien las leyó contra su reglamento (`fbi.ai.context.REVIEWED_ZONES`, 54 temporadas). Faltaba algo: la revisión se hizo con las palabras que el proveedor daba ese día, y el proveedor las cambia después.

Lo medí en producción, en solo lectura, con las tablas guardadas de los 30 días hasta el 14-dic. De las 54 temporadas revisadas, el proveedor cambió las palabras de 4:

- **Liga Pro de Ecuador:** el 13-dic a las 23:56 UTC, horas después de su revisión, el 4.º del grupo de campeonato pasó de «Copa Libertadores (Qualification)» a «Copa Sudamericana (Qualification)».
- **Superliga india:** su tabla llegó dos veces, el 5-dic, sin la fila de uno de sus puestos de la siguiente fase.
- **Eerste Divisie y Division 1 de EAU:** cambiaron antes de su revisión.

Las palabras deciden las zonas. Una revisión hecha con otras palabras no vale para las nuevas.

## Qué hace ahora

- Para cada temporada revisada se guardan las palabras de sus tablas tal como estaban al revisarla (`fbi.ai.reviewed_words`). Son, por tabla del proveedor, los puestos que llevan descripción y esa descripción.
  - Se tomaron de la tabla guardada a las 20:00 UTC del 13-dic o antes, después de las revisiones de ese día (IA-362, IA-363 e IA-368).
  - La fase liga de la Champions y de la Europa League (revisadas el 14-dic) y el Paulistão 2027 tenían entonces las mismas palabras que en su revisión.
  - Son 64 tablas de 54 temporadas.
- Si una tabla de una temporada revisada llega con otras palabras, no se cuenta ninguna de sus zonas, igual que con una temporada sin revisar. Se cuenta solo el puesto de cada equipo.
  - Basta cualquier cambio: otra descripción, un puesto que la gana o la pierde, las mismas palabras en otros puestos o una tabla que la revisión no vio.
  - Un puesto sin descripción no cuenta: dos equipos más sin zona no cambian nada.
- El worker escribe una vez al día, por tabla y redacción, `ai.packet.zones_words_changed`, con la liga, la temporada, la tabla y las palabras que trae ahora. Así puede revisarla otra vez quien la lea.
- Una temporada entra con su revisión y con las palabras de ese día. Nunca porque sus palabras parezcan bien.

Hoy afecta a una sola tabla: el grupo de campeonato de la Liga Pro de Ecuador. Sus plazas internacionales ya no se contaban (IA-363), y su temporada terminó el 13-dic: el cambio llegó con su tabla final, poco después del último partido (que empezó a las 21:30 UTC).

## Comprobado

- **En local:**
  - Pruebas unitarias: cada temporada revisada tiene sus palabras y ninguna otra las tiene. Las 64 tablas, con sus palabras, valen en cualquier orden de filas, y cada tipo de cambio las invalida. El caso de Ecuador queda escrito como prueba.
  - Prueba de integración con un paquete real: con las palabras revisadas vuelven la zona de descenso y la distancia a ella. Con otras palabras quedan solo los puestos y no hay frase de lo que cambia el partido, y el registro se escribe una sola vez.
  - Las pruebas inventan sus ligas, así que en ellas todas las palabras cuentan como revisadas (`tests/conftest.py`). Las de esta pieza leen la regla de producción.
  - Batería unitaria completa y 106 pruebas de integración de paquete, tabla, zonas, lectura y crónica. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic a las 08:00 UTC, en solo lectura y con `FBI_CONTEXT_PLACES=on` como producción, con `main` (`365fb66b`) y con la rama:
  - las frases de tabla de la crónica, en español y en inglés, los hechos de la lectura y el puesto salen iguales en los 383 equipos de los partidos de los cinco días siguientes;
  - las 236 frases de lo que cambia el partido, también.
- **Prueba de que la regla actúa sobre tablas reales:** con una palabra de la Premier League cambiada solo en la medición, sus dos equipos de esos días (Hull City y Tottenham) pierden la zona y se quedan con el puesto («Hull City es 11.º en la tabla.»). Los otros 381 no cambian.

## Lo que no hace

- No mira las rondas: un cambio de nombre de ronda del proveedor sigue sin alarma propia.
- No revisa ninguna liga. Cuando el registro escribe una tabla con palabras nuevas, alguien tiene que leerla contra su reglamento y añadir sus palabras con la fuente.
