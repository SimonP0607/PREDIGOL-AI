# IA-334 · La zona de descenso se juzga del equipo nombrado (10-dic-2026)

**Qué pasó.** Hice un séptimo LAB de plazas el 10-dic, con IA-323 a IA-333 desplegados y `FBI_CONTEXT_PLACES=on` solo en ese proceso. Solo había 13 partidos con plaza v6 en las 48 h siguientes: 13 crónicas aceptadas (7 enteras y 6 salvadas), con 23 llamadas y US$ 0,04 del presupuesto de laboratorio. Revisé a mano todas sus frases sobre la tabla. Lo corregido antes ya no aparece. Pero en lo aceptado quedó un error en una crónica, en los dos idiomas y en dos párrafos:

- «Mega Sport está en zona de descenso, en puesto 19, mientras **Proxy ocupa una posición de descenso** con una ventaja de margen de 1 punto sobre esa zona»: Proxy está un punto por encima.

**La causa.** La comprobación de IA-304 solo pedía que algún dato citado pusiera a *algún* equipo en la zona de descenso. Aquí el Mega Sport lo está, así que pasaba cualquier frase de la zona, fuera de quien fuera.

**Qué cambia.**

- «en zona / ocupa una posición / en puestos de descenso», «in the relegation zone / in a relegation place» se juzgan también para el equipo del que habla la frase (el último nombrado, «el local», «el visitante»), como las plazas de IA-323. Si un dato citado lo pone por encima de la zona y ninguno dentro, la frase se quita.
- «un equipo en zona de descenso y otro a dos puntos de ella», «a side in the relegation zone and one…» hablan de *algún* equipo: se juzgan con todos los citados.
- «the visitor» y «the visiting side» se leen como el visitante.
- «zona de permanencia» no es la zona de descenso.

**Comprobado.**

- Sobre las frases aceptadas de los siete LAB de plazas: IA-334 quita las 4 frases de Proxy y «el Folkestone Invicta marca la zona de descenso a 8 puntos por arriba» del tercer LAB (que IA-328 no quitaba porque el Walton sí estaba en zona). Ninguna otra.
- Repetición de solo lectura de 7 días, sin llamar a ningún modelo: 635 crónicas de lectores con la misma huella de entrada y 17.168 frases. IA-334 rechaza **8 frases más**, y las 8 son falsas: equipos empatados a puntos con la zona pero por encima, contados como si estuvieran dentro («Raków está en zona de descenso con los mismos puntos que la zona inferior», «Wisla en la zona de descenso», «el Sassuolo está en zona de descenso, a 0 puntos de la salvación»).
- Una primera versión rechazaba además 7 frases ciertas («un duelo entre un equipo en zona de descenso y otro a dos puntos de ella»; «the visitor sits 21st, in the relegation zone»); se corrigió antes del PR.
- Prueba unitaria `test_the_relegation_zone_of_the_side_named_ia334`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden lecturas a una comprobación que ya existe; una crónica puede llegar con una frase menos. Vuelta atrás: revertir el commit. No cambia la huella de entrada, el prompt ni ningún interruptor.
