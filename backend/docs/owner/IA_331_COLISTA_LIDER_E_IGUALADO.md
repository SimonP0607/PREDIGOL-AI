# IA-331 · «Colista», «lidera su zona» e «igualado con la cabeza» (9-dic-2026)

**Qué pasó.** Hice un quinto LAB de plazas, ya con IA-323 a IA-329 desplegados y `FBI_CONTEXT_PLACES=on` solo en ese proceso. Fueron 30 partidos y 30 crónicas aceptadas (16 enteras y 14 salvadas), con 57 llamadas y US$ 0,08 del presupuesto de laboratorio. Revisé a mano todas sus frases sobre la tabla. Las formas corregidas hasta ahora ya no aparecen, y el descenso directo y la promoción de descenso salen bien («Kryvbas KR es 14.º, con 2 puntos de margen sobre la plaza de descenso directo, y ocupa la plaza de playoff de descenso»). En lo aceptado quedaron tres frases falsas de otro tipo:

- «El local ocupa **la última posición de la tabla**» / «sit bottom of the table» de Chesham United, 21.º en una liga de 24.
- «Hednesford Town **lidera su zona de playoff** de ascenso en la cuarta posición»: el playoff va del 2.º al 7.º.
- «Polessya llega **igualado en puntos con la cabeza de la tabla**» / «level on points with the top»: es el líder, con un punto de ventaja.

**Qué cambia.**

- «la última posición / el último lugar / colista / cierra la tabla» y «bottom of the table / last place» son un puesto que ningún dato da: los datos no dicen cuántos equipos tiene la tabla. La frase se quita, como «la primera plaza fuera» (IA-328). No se quitan «En último lugar, …» ni «alejarse del fondo de la tabla».
- «lidera / encabeza la tabla, su zona, la carrera…», «es líder», «lead the table», «league leaders» exigen un dato citado que ponga primero a alguno de los equipos citados. Basta con cualquiera, porque «el líder de la tabla» a menudo no es el último equipo nombrado («Lazio recibe a Atalanta, en un partido entre el líder de la tabla y…»). No se juzga a un jugador que lidera la tabla de goleadores.
- «igualado en puntos con la cabeza / el líder», «colíder», «level on points with the leaders» exigen un dato citado con distancia 0.

**Comprobado.**

- Sobre las frases aceptadas de los cinco LAB de plazas (544), sin llamar a modelos: IA-331 quita las 5 frases falsas del quinto LAB (3 en español y 2 en inglés) y ninguna otra.
- Repetición de solo lectura de 7 días, sin llamar a ningún modelo: 478 crónicas de lectores con la misma huella de entrada y 12.946 frases. IA-331 rechaza **3 frases más** que el código desplegado:
  - «El Académico de Viseu ocupa la última plaza de competición internacional»: es falsa, porque está un punto por debajo de esa plaza;
  - «… con el Tottenham recibiendo al Arsenal, líder de la tabla» y su inglés: es cierta (el Arsenal era 1.º), pero la frase no cita ningún dato de la tabla. Se quita igual que cualquier puesto sin dato citado (IA-323).
- Una primera versión pedía que el líder fuera el último equipo nombrado, y en la repetición rechazaba dos frases ciertas («un duelo entre el líder de la tabla y el séptimo clasificado» de Heracles, y lo mismo de Lazio). Por eso basta con que cualquier equipo citado sea 1.º.
- Prueba unitaria `test_the_last_place_leading_and_level_with_the_top_ia331`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden comprobaciones. Un «colista» cierto también se quita, porque ningún dato lo confirma; la crónica pierde esa frase y no se pierde entera. Vuelta atrás: revertir el commit. No cambia la huella de entrada, el prompt ni ningún interruptor.
