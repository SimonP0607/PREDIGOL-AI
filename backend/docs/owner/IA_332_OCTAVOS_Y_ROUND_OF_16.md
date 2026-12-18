# IA-332 · «Octavos de final» es «Round of 16» (10-dic-2026)

**Qué pasó.** Al revisar la cobertura C-11 del 9-dic encontré que 3 de los 6 partidos que se quedaron sin crónica solo por rechazos o respuestas inválidas eran de los octavos de la Copa del Emperador. En los tres aparecía el mismo motivo: «the English says other numbers than the Spanish».

La causa: el inglés dice «the Round of 16» y el español «los octavos de final», sin ningún número. La comparación entre idiomas veía un 16 en inglés y ninguno en español, y quitaba la frase. Si era la primera del resumen, a veces se perdía la crónica entera.

**Medido en 14 días (solo lectura):**

- De las 162 crónicas de lectores escritas para un partido de «Round of N», solo 64 se aceptaron (40 %). En los partidos de jornada de liga se acepta el 60 %.
- 90 frases inglesas rechazadas por «otros números» nombraban una «Round of N», en 67 partidos. 71 de ellas estaban en crónicas rechazadas enteras (54 partidos).

**Qué cambia.** Al comparar el español con el inglés, una ronda eliminatoria nombrada con su número no cuenta como cantidad: «Round of 16», «round of sixteen», «ronda de 16», «1/8 de final». Se quita de los dos idiomas, también cuando el español nombra la ronda como la competición («dieciseisavos de final (Round of 128)»). Cada idioma sigue comprobando sus cifras contra los datos, y un marcador distinto sigue rechazándose.

**Comprobado.**

- Sobre las 18.139 parejas de frases de las 1.322 crónicas de lectores aceptadas en 14 días, el cambio no cambia el veredicto de ninguna. Una primera versión sí volvía desigual una pareja, por el «(Round of 128)» dentro del español; por eso se quita en los dos idiomas.
- Prueba unitaria `test_a_knockout_round_named_with_its_number_is_no_quantity_ia332`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo afecta a la comparación entre idiomas y la hace menos estricta únicamente con ese nombre de ronda. Vuelta atrás: revertir el commit. No cambia la huella de entrada, el prompt ni ningún interruptor.
