# IA-325 · «Hace 0 meses» pasa a ser «hace menos de un mes» (8-dic-2026)

**Qué pasaba.** Cuando el último enfrentamiento es de este mes, por ejemplo la ida de una eliminatoria, el dato del cara a cara dice `months_ago = 0`. La crónica lo copiaba tal cual: «El último duelo, hace 0 meses, terminó 2-1».

**Medido (solo lectura, crónicas de lectores de 7 días hasta el 8-dic).**

- 29 frases en 16 crónicas decían «hace 0 meses» o «0 months ago».
- Apareció también en la muestra v4 del 8-dic (Antofagasta–San Marcos de Arica).
- Una frase empezaba con «Hace 30 meses» o más. IA-306 no la pasaba a años porque solo leía «hace» en minúscula.

**Qué cambia.** El arreglo de estilo de IA-306 (`tidy`), que se aplica a la v3 y a la v4 antes de comprobar cada frase, cambia dos cosas:

- «hace 0 meses» pasa a «hace menos de un mes», y «0 months ago» a «less than a month ago»;
- «Hace N meses» al principio de una frase se trata igual que en minúscula: «Hace 30 meses» pasa a «Hace más de 2 años».

**Lo que no cambia.**

- «hace 10 meses» y «10 months ago» se quedan igual.
- No cambia ningún dato.
- La comprobación de cifras sigue igual: el «0» ya no aparece en la frase.

**Comprobado.** Prueba unitaria en `test_a_meeting_of_two_years_or_more_is_told_in_years_ia306`. Pasan las 1.154 pruebas unitarias de narrativa, crónica, historia, lectura y v4. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo cambia el texto de esas expresiones. Las crónicas ya escritas no se reescriben por esto. Vuelta atrás: revertir el commit.
