# IA-330 · «K de sus últimos M» se comprueba con los resultados citados (8-dic-2026)

**Qué pasó.** En la quinta muestra v4 (8-dic) una crónica decía «ha ganado cuatro de sus últimos seis» de un equipo cuyos datos citados son cinco resultados con tres victorias. La comprobación de cifras no lo vio: solo exige que cada número aparezca en algo de lo citado, y un 4 y un 6 estaban en otros datos de la frase. Nunca comprobaba que el 4 y el 6 fueran juntos.

**Qué cambia.** En la crónica (v3 y v4), una frase que cuenta victorias, derrotas o empates de los últimos partidos de un equipo («ganó dos de sus últimos cinco», «dos derrotas en sus últimos seis», «won four of their last six») se compara con los resultados citados de ese equipo:

- su forma (la secuencia de resultados) o sus resultados uno a uno;
- si el recuento no coincide, la frase se quita;
- si ningún dato citado da esos últimos partidos (por ejemplo, «seis» cuando la forma citada tiene cinco), también se quita.

No se juzga: un recuento en casa, fuera, en una competición o ante el rival de hoy («en sus últimos cinco en casa», «de los últimos cinco enfrentamientos»), ni una frase que cite el cara a cara o el historial en ese estadio. Si el recuento es cierto para cualquiera de los equipos citados, tampoco se quita.

**Comprobado.**

- Repetición de solo lectura de 7 días, sin llamar a ningún modelo: 478 crónicas de lectores con la misma huella de entrada y 12.946 frases. IA-330 rechaza **6 frases más** (3 crónicas, en los dos idiomas), y las 6 son falsas:
  - «Genk llega con una victoria en sus últimos seis partidos»: su forma es WLLLWD, dos victorias;
  - «Sydney llega con una victoria en sus últimos seis partidos»: LDWLWD, dos victorias;
  - «Al-Gharafa llega con dos victorias, dos empates y dos derrotas en sus últimos seis»: LLWLWL, dos victorias, ningún empate y cuatro derrotas.
- Prueba unitaria `test_a_record_of_the_last_matches_is_checked_against_the_cited_results_ia330`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añade una comprobación. Una crónica puede llegar con una frase menos; ninguna de las 3 de la repetición se habría perdido. Vuelta atrás: revertir el commit. No cambia la huella de entrada, el prompt ni ningún interruptor.
