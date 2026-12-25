# Las letras de la imagen de un partido compartido

`letters.npz` lleva las letras de Archivo ya dibujadas: el servidor las pone una detrás de otra y no necesita ninguna biblioteca de dibujo
(PM-14-09, BE-146). Se hizo una vez, el 24-dic-2026, fuera del servidor, con `fonttools` y `pillow`. Solo hay que rehacerlo para cambiar de letra,
de grosor o para añadir signos.

| Dentro | Qué es |
|---|---|
| `wide_…` | Archivo de 800 de grosor y 118 % de ancho, a 96 px: los equipos, el marcador y las siglas |
| `text_…` | Archivo de 600 de grosor y 100 % de ancho, a 64 px: todo lo demás |
| `…_pixels` | Los dibujos, uno detrás de otro: cuánto cubre la letra cada píxel, de 0 a 255 |
| `…_index` | Una fila por letra: su código, dónde empieza su dibujo, ancho, alto, cuánto se separa por la izquierda, a qué altura de la línea empieza y cuánto avanza (en 1/64 de píxel) |
| `…_pairs` | Lo que se acercan o se separan dos letras seguidas (en 1/64 de píxel), de la propia letra |
| `mark` | El escudo de PrediGol a 64 x 64 (`web/public/brand/predigol-mark-128.png`) |

Son 378 signos: el alfabeto latino con los acentos de Europa, Turquía y Vietnam. Una letra que no está sale sin su acento, o no sale.

## Cómo se hizo

1. De `@fontsource-variable/archivo` 5.3.0 (la letra que usa la web), los tres trozos `latin`, `latin-ext` y `vietnamese` del fichero `standard-normal`.
   Con `fontTools.varLib.instancer` se fija cada estilo (`wght=800, wdth=118` y `wght=600, wdth=100`) y con `fontTools.merge` se juntan.
2. La separación entre letras sale de la tabla `GPOS` (`kern`) de cada trozo; se guardan los pares que mueven más de 0,6 píxeles.
3. Con `PIL.ImageFont.getmask2(letra, mode="L", anchor="ls")` se dibuja cada letra a 96 o a 64 píxeles, y con `getlength` se toma su avance.
4. Todo se guarda con `numpy.savez_compressed`.

Archivo es de The Archivo Project Authors, con licencia SIL OFL 1.1 (`OFL.txt`).
