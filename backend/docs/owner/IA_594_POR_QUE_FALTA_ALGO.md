# IA-594 · La consola dice en español por qué falta algo

**Estado (27-dic-2026): escrito y probado en local. Sin migración ni interruptor.**

Punto 24 de la lista de UX del 26-dic-2026: los motivos de la API («The pick engine has not produced any pick yet.») estaban solo en inglés. La consola en español ya no los enseñaba, así que una página vacía no decía por qué lo estaba.

## Qué cambia

- Cada respuesta y cada parte de una respuesta llevan, al lado de `reason`, su `reason_es`: el mismo motivo en español. `reason` no cambia.
- Son 163 motivos, en una sola tabla (`fbi/api/reason_words.py`). Los que dependen del partido, del día o de un número lo dicen: «Todavía no hay informe del 27 de diciembre de 2026: se escribe a las 6:00 a. m. de Colombia, o cuando se pide.»
- Ninguno nombra una orden del servidor, un interruptor, una tabla ni de quién son los datos.
- La consola ya los usa: en español sale `reason_es`; en inglés, `reason`; y si no hay ninguno de los dos, las palabras de la página, como hasta hoy.

## Reglas

| Regla | Detalle |
|---|---|
| Un motivo nuevo | Va con su frase en la tabla. La prueba lee todos los motivos que escribe la API, también los que guarda una constante, una tabla o una función, y falla si a uno le falta |
| Un código (`no_live_matches`) | No lleva `reason_es`: la web tiene sus palabras |
| Un motivo que ya está en español | Tampoco: la web lo enseña tal cual |
