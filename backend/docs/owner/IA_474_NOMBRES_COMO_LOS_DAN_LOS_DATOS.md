# IA-474 · Los jugadores se nombran como los dan los datos: sin nombres de pila inventados

*Intelligence, 17-dic-2026. Sale de leer la decimoquinta tanda de la v4 («Vladimir Lučić» de un «V. Lučić») y de buscar lo mismo en 14 días de crónicas de lectores. Vale para la crónica de lectores y para la v4.*

## Qué pasaba

El proveedor nombra a muchos jugadores con la inicial: «V. Osimhen», «R. Terrats», «K. Palmer». El modelo les ponía un nombre de pila que ningún dato da, y a veces no era el suyo:

- «Victoria Osimhen and Ross Sallai are out with a knee injury and a hamstring injury respectively.» Son Victor Osimhen y Roland Sallai.
- «Los jugadores clave de Luton Kyle Palmer y Mason Andersen están de baja por lesión.» Según el proveedor, son Kasey Palmer y Magnus Andersen.
- «Samuel Leach Holm ha marcado 2 goles…; …mientras que Ibrahim Amundsen y Bjørn Fiabema son duda.» Son Isak Amundsen y Bryan Fiabema.
- «Rubén Terrats», de Ramón Terrats; «Abou Kanté», de Abdoulaye Kanté; «Nathan Mukiele», de Nordi Mukiele.

En 14 días, 1.537 frases daban un nombre de pila a un jugador que los datos nombran con la inicial. Comparados con los nombres del propio proveedor, 799 eran el suyo y 493, otro: muchos, una forma corta (Josh, Will, Tim), y bastantes, de otra persona. Otras 245 eran de jugadores sin ficha en el proveedor.

## Qué hace

- Antes de los controles, un nombre de pila dicho justo delante del apellido de un jugador que los datos nombran con la inicial se escribe como lo escriben los datos: «Victoria Osimhen» pasa a «V. Osimhen».
- Si una noticia da ese nombre completo, se queda: «Jacob Murrell», de una noticia sobre J. Murrell.
- No cambia ninguna otra palabra. Las palabras que no son un nombre de pila no se tocan («Alongside Nusa…», «Luego…»), ni los jugadores que los datos ya dan con su nombre completo.
- No se rechaza nada y no cuesta ninguna llamada al modelo. Las crónicas que ya están a la vista se corrigen en su siguiente repaso, sin modelo.

## Medido

En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos a la hora de cada una; 2.005 crónicas de lectores y 65 de la v4 en sombra), la rama reescribe 326 frases de 108 crónicas de lectores y 8 frases de 3 v4; casi todas las demás traían el nombre completo de una noticia. Leí las 188 palabras distintas que tomó por nombre de pila: todas lo son. La primera versión tomaba también «Alongside»; se corrigió antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Va encima de #911.
