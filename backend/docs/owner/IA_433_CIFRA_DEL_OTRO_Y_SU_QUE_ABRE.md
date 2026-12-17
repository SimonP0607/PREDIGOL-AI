# IA-433 e IA-434 · La cifra de un equipo dicha del otro y el «su» que abre un párrafo

*Intelligence, 17-dic-2026. Salen de la séptima muestra de la v4 en el laboratorio: los 24 partidos de la sexta, escritos otra vez con IA-427 a IA-432. Son controles comunes: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

- **La cifra del otro equipo (IA-433).** «El xG del equipo local, de 1,00 por partido frente a los 1,04 encajados por Maniema Union…». El 1,04 son los goles esperados en contra del CR Belouizdad; los del Maniema Union son 0,68. El control de números veía el 1,04 entre los datos citados y lo dejaba pasar: nadie miraba de qué equipo era.
- **El «su» que abre un párrafo (IA-434).** El párrafo de forma de Almería – Valladolid, que habla de los dos equipos, empezaba con «Su último resultado fue un empate 3-3 en casa ante el Albacete…», que es de Almería. Justo antes, el lector acababa de leer «Valladolid es 10.º en la tabla…», así que se lo daba a Valladolid. Solo la frase siguiente nombraba a Almería. IA-423 ya rechazaba el «su» que va después del otro equipo dentro de su párrafo, pero no el que abre el párrafo.

## Qué hace

- **IA-433 (`FIGURE_OF_OTHER`, `_figure_of_other_problem`).** Una cifra con decimales que es de los goles o los goles esperados por partido de un solo equipo (`SIDE_FIGURES`), atada con sus palabras al nombre del otro, se rechaza si ninguna cifra de ese otro equipo es ese número. Se lee la cifra seguida de hasta cuatro palabras de cifra (`TIE_WORDS`) y «de», «del» o «por» con el nombre («los 1,04 encajados por Maniema Union», «frente a 1,0 del Valladolid»), y en inglés también «Leeds's 1.04». Una cifra atada de otra forma («la defensa del Worksop, que ha recibido 1,33») o a «el local» no se lee.
- **IA-434 (`OPENS_ON_OTHER`).** Un párrafo que habla de los dos equipos y empieza con «Su» o «Sus» de uno solo se rechaza si el último equipo nombrado antes, tal como lo lee el lector, es el otro o no hay ninguno. Cuenta también lo que escribe el código al final de la entradilla (`code_told`): la tabla, quién está clasificado y lo que vale cada resultado de una vuelta. El párrafo propio de cada equipo de la crónica de lectores (`OWN_PARAGRAPHS`) y una frase de los dos equipos («Sus últimos 8 duelos…») no cambian.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás (IA-264, IA-413 e IA-417).

## Medido

- **En la muestra del laboratorio:** IA-433 rechaza la frase de Belouizdad, comprobado en el servidor con sus datos de verdad (el paquete desplegado la deja pasar). IA-434 rechaza el párrafo de Almería (prueba con la misma forma).
- **En las crónicas guardadas del 3 al 16-dic (solo lectura):**
  - Lectores, 1.931 crónicas: 21 cifras atadas así a un equipo (2 en español y 19 en inglés), todas bien. Ningún párrafo de los dos equipos empieza con «su» de uno solo. No se quita nada.
  - v4, 65 crónicas: 7 cifras atadas, todas bien, y ningún párrafo con «su» al principio.
- Son errores raros, pero de los que la lectura a mano de la v4 no deja pasar: cada uno es una frase falsa o leída del equipo equivocado.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello. Para UX no cambia nada.
