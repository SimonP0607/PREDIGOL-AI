# IA-364 · Un nombre de jugador mal codificado no se escribe en la crónica básica

**Estado (13-dic): probado en local. La crónica básica sigue apagada.**

## Qué pasa

Hay 787 de los 224.127 jugadores de `core.players` con el nombre mal codificado (leído el 13-dic). El nombre está guardado en UTF-8, pero se leyó byte a byte como Latin-1, así que cada letra fuera del ASCII se convierte en dos o tres caracteres raros. Ejemplos:

- «M. TufekoviÄ» en vez de Tufeković.
- «J. GarcÃ­a» en vez de García.
- «B. Ãsmundsdóttir» en vez de Ásmundsdóttir.

La ingesta de identidades (`fbi.ingestion.identity`) los vuelve a escribir así en cada pasada. En equipos, estadios y competiciones no hay ninguno.

La crónica básica (IA-343, apagada) nombra jugadores en dos frases: quién es baja y los goles de un jugador en los últimos partidos. Copiaría el nombre roto.

## Qué hace ahora

Si el nombre de un jugador se lee como UTF-8 tomado por Latin-1 (`MISREAD`), ese jugador no se nombra:

- En las bajas, se deja fuera. Si era la única baja, no hay frase de bajas.
- En los goles, no hay frase.

El nombre no se arregla. Arreglar los bytes es adivinar lo que quiso decir el proveedor. Los nombres bien guardados se escriben como siempre, también los que llevan tildes, ñ, ø, å, ğ o ł.

## Comprobado

- En local, con nombres reales: los siete casos rotos se detectan. Ninguno de 22 nombres bien escritos, con letras de muchos idiomas, se toma por roto.
- La crónica básica sin el nombre roto, y con él cuando está bien escrito. Pasan las 183 pruebas de la crónica básica, la de lectores y la tabla; ruff y mypy, limpios.

## Lo que no es de esta pieza

Corregir los nombres en su origen le toca a backend, en la ingesta de identidades. Mientras tanto, la lectura que ve UX también puede mostrarlos rotos.
