# IA-324 · El segundo puesto de una pareja también se comprueba (8-dic-2026)

**Qué pasó.** La crónica de Swansea–Bolton se reescribió a las 09:59 UTC del 8-dic, con el interruptor de plazas en sombra. Decía: «Swansea ocupa la quinta posición, en zona de ascenso, y Bolton **la sexta**, a cinco puntos de la zona de ascenso directo». Ningún dato le da un puesto a Bolton, que está 5 puntos por debajo de la zona.

IA-323 comprueba los puestos escritos con palabras («ocupa la sexta posición», «es tercero»). Aquí el segundo puesto va sin la palabra «posición» porque se sobreentiende, y por eso no se leía.

**Qué cambia.** Si una frase ya da un puesto, un puesto suelto que viene después («y Bolton la sexta», «and Bolton sixth») se comprueba igual que el primero: contra el puesto que el dato de zona da a ese equipo.

**Lo que no cambia.**

- «Carrarese ocupa la séptima posición y Pisa la sexta» sigue pasando si Pisa es 6.º.
- Un ordinal suelto sin un puesto antes no se lee: «se han enfrentado dos veces: la primera, en 2019».

**Comprobado.**

- **Repetición de solo lectura**, sin llamar a ningún modelo. Abarca las crónicas de lectores aceptadas del 1 al 8-dic hasta las 10:30 UTC: 463 crónicas que se reconstruyen con la misma huella, con 12.496 frases.
- IA-324 rechaza 4 frases más que IA-323, y las 4 son falsas:
  - «Swansea ocupa la quinta posición… y Bolton la sexta» y su inglés «and Bolton sixth»;
  - «Girona ocupa la quinta posición… y Valladolid la sexta» y su inglés.

  En los dos casos, el segundo equipo está 5 puntos por debajo de la zona y no puede ser 6.º.
- Prueba unitaria `test_the_second_position_of_a_pair_is_checked_too_ia324`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añade una lectura dentro de la comprobación de puestos de IA-323. Vuelta atrás: revertir el commit. No hay migraciones ni interruptores.
