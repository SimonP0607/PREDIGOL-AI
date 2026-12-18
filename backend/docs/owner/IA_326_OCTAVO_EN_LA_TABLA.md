# IA-326 · «Octavo en la tabla» y «la plaza de la UECL» (8-dic-2026)

**Qué pasó.** Hice un LAB con el código desplegado (IA-323 e IA-324), con `FBI_CONTEXT_PLACES=on` solo en ese proceso y con el presupuesto de investigación. Fueron 30 partidos, de los que salieron 29 crónicas aceptadas, y revisé a mano todas sus frases sobre la tabla. Encontré dos defectos que las comprobaciones no veían:

- «El Cardiff, **octavo en la tabla** y a 8 puntos de los playoffs de ascenso». Ningún dato le da un puesto al Cardiff. Además, el 8.º de esa tabla está dentro del playoff, así que la frase se contradice.
- «El Rayo está a 4 puntos de la plaza de la **UECL**»: es el código interno de la plaza, no su nombre.

Hay un tercer caso que esta corrección no cubre: «Polessya … en la misma posición que la de la plaza de la Conference League que ocupa un punto por encima». Es una frase confusa y se queda anotada.

**Qué cambia.**

- Un puesto dicho junto al nombre («octavo en la tabla», «eighth in the table») se comprueba como «es octavo» (IA-323): contra el puesto que el dato de zona da a ese equipo.
- «UCL», «UEL» y «UECL» se tratan como códigos del sistema, igual que «ppg» (IA-311). La frase que los usa no se muestra; el lector debe leer «Champions League», «Europa League» o «Conference League».

**Comprobado.**

- Hice una repetición de solo lectura de 7 días, sin llamar a ningún modelo: 474 crónicas de lectores con la misma huella de entrada y 12.802 frases. IA-326 rechaza una sola frase más que el código desplegado: «Marine, fourth in the table, 4 points off the promotion zone». Es falsa, y su versión en español ya la rechazaba IA-323.
- Con el interruptor en sombra no aparece ningún código «UCL», «UEL» o «UECL».
- Prueba unitaria `test_a_position_beside_the_name_and_the_code_of_a_place_ia326`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden dos lecturas a comprobaciones que ya existen. Vuelta atrás: revertir el commit. `FBI_CONTEXT_PLACES` sigue en sombra.
