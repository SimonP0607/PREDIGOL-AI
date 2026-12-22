# IA-381 · Los enfrentamientos, contados como son

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

El cara a cara de la crónica son los últimos enfrentamientos que PrediGol tiene guardados: ocho como mucho, menos si sus partidos no llegan más atrás. El primero es el más reciente. La crónica de lectores contaba dos cosas que ese dato no dice.

- **Un total de enfrentamientos.** «Los dos equipos se han enfrentado ocho veces» de Villarreal – Real Sociedad y de Arsenal – Bournemouth; «se han enfrentado ocho veces en el historial» de Parma – Fiorentina; «The two sides have met 8 times». Son los ocho últimos, no todos. La crónica básica ya lo escribe bien: «En sus últimos 8 enfrentamientos…».
- **Como el más reciente, un enfrentamiento que no lo era.** En la de FC Nordsjaelland – Lyngby de hoy (saque a las 18:00 UTC):

  > «El encuentro más reciente, un empate 3-3 en el campo del Lyngby en la Superliga, fue hace dos meses; la ida de la DBU Pokalen terminó 4-0 para el Lyngby.»

  El más reciente fue el 0-0 de la semana pasada, que la misma crónica cuenta en otro párrafo. Otro ejemplo: «El duelo más reciente fue una derrota 0-2 de Lazio en la Serie A hace diez meses, antes de un empate 2-2 en la Coppa Italia hace nueve meses».

## Qué hace ahora

- **Total de enfrentamientos.** No pasa una frase que diga cuántas veces se han enfrentado («se han enfrentado ocho veces», «se han medido en cuatro ocasiones», «have met eight times», «have faced each other twice»), salvo que en la misma parte de la frase diga que son los últimos o los que hay en los datos («en los últimos tres años», «en el registro de estos datos», «in the last three seasons»). Si la frase cita una noticia, el total es de la noticia y no se juzga.
- **El más reciente.** No pasa una frase que cuente «el más reciente», «el último duelo», «la última vez que se enfrentaron», «the most recent meeting» o «the last meeting» y cite enfrentamientos por su referencia sin citar el primero, que es el más reciente. Si la frase cita un resultado del equipo o la ida de una eliminatoria, no se juzga: «su victoria más reciente» es un resultado.
- Si la frase no pasa, se quita, como cualquier frase que no pasa un control, con el mismo rescate de siempre. Al escribir una crónica nueva, el modelo recibe el motivo en su segundo intento. Las crónicas a la vista también se repasan en cada vuelta del trabajo (IA-340), sin llamar a ningún modelo: pierden esa frase y, si el párrafo del cara a cara se queda vacío, se conservan sin él.

## Comprobado

- **En local:** prueba unitaria con los casos publicados en los dos idiomas: rechaza los totales y el «más reciente» de Nordsjaelland – Lyngby; deja pasar «En sus últimos ocho enfrentamientos…», los totales con «últimos» o «registro», una frase con el primero citado, una sin «más reciente» y la victoria más reciente de un equipo. Una prueba anterior (IA-324) usaba como ejemplo «Se han enfrentado dos veces: la primera…», que es justo un total sin dato; cambié la frase sin cambiar lo que comprueba. Las pruebas de los demás controles de la crónica, sin cambios. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura y sin llamar a ningún modelo, con el código de esta rama: las 1.834 crónicas de lectores aceptadas del 30-nov al 14-dic.
  - **Totales:** rechaza 225 frases de 122 crónicas (112 partidos), en español y en inglés. Las leí todas. Casi todas son el ocho del tope («Arsenal y Bournemouth se han enfrentado 8 veces», «Frankfurt y Werder se han enfrentado 8 veces»). Alguna puede ser cierta por casualidad, por ejemplo dos enfrentamientos en una liga de un equipo recién ascendido, pero ninguna la dice un dato: los datos empiezan en un año y guardan ocho como mucho.
  - **El más reciente:** rechaza 26 frases de 13 crónicas. Las leí todas: en las 13, el enfrentamiento contado como el más reciente no lo era. En una (Al-Hilal – Al Kholood) la frase en español habla de «las cinco últimas visitas» y la inglesa, del último enfrentamiento: las dos se quitan.
  - En total pierden alguna frase 135 de las 1.834 crónicas (7 %). En 14 el párrafo del cara a cara se queda vacío y la crónica se conserva sin él. Ninguna se retira entera.
  - Entre las crónicas a la vista de los partidos de hoy, 14-dic, tienen una de esas frases las de FC Nordsjaelland – Lyngby, Ferencváros – Puskás Akadémia, Vanspor – Esenler Erokspor y Aveley – Enfield Town. La pierden en la primera vuelta del trabajo después del despliegue.

## Coste

Ninguno en las crónicas ya publicadas: el repaso no llama a ningún modelo. En las nuevas, una frase rechazada pide el segundo intento que ya existe (como mucho dos llamadas por crónica), con el motivo. Si el 7 % de las crónicas necesitara ese intento, serían unas 9 llamadas más al día, dentro del presupuesto de lectores.

## Lo que no hace

- No comprueba un total que venga de una noticia citada: es de la noticia.
- No juzga una frase que cuenta el más reciente citando solo el bloque del cara a cara (`P:h2h`), sin el enfrentamiento por su referencia.
- No cambia lo que se le dice al modelo: las frases rechazadas le llegan como motivo en el segundo intento, como las de cualquier otro control.
