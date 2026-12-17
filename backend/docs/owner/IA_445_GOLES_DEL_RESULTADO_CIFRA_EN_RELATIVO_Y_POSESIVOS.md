# IA-445 a IA-448 · Los goles de un resultado, la cifra de un equipo pegada al otro, el «En sus últimos…» que no es de quien parece y «sus últimos 1»

*Intelligence, 17-dic-2026. Salen de la décima muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de IA-442 a IA-444 (#903). La muestra dio 20 de 24 aceptadas (83,3 %; los 4 rechazos fueron justos) y 0 inválidas. En la lectura a mano de las 20, 3 tenían frases falsas. Son controles comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **Los goles de un resultado (IA-445).** «El Torquay encajó dos goles en su última derrota ante el Dover.» Perdió 2-3 en casa: marcó dos y encajó tres. El «dos» escrito con letras no se comprobaba (se usa en «los dos equipos»), y el 2 sí está en el resultado, como goles a favor.
- **La cifra de un equipo pegada al otro (IA-446).** «…se enfrenta a un Crawley Town que ha encajado 1,33 por partido.» El 1,33 es lo que encaja el York; el Crawley encaja 1,0. IA-433 solo miraba la cifra unida al equipo con «de», «del» o «por» («los 1,04 encajados por Maniema Union»).
- **El «En sus últimos…» que no es de quien parece (IA-447).** En el Maccabi Netanya - Beitar Jerusalem se quitó la primera frase del párrafo de forma, la que nombraba al Maccabi Netanya. Quedó «En sus últimos 5 partidos en casa ha ganado 3, empatado 1 y perdido 1», del Maccabi Netanya, justo después de «Beitar Jerusalem es 5.º en la tabla». Más abajo, tras una frase que nombraba al Maccabi Netanya, venía «En sus últimos 4 partidos como visitante ha ganado 2 y empatado 2», que es del Beitar. El lector se lleva los datos cambiados. Los controles del posesivo (IA-417, IA-423 e IA-434) solo miraban «Su» o «Sus» como primera palabra.
- **«Sus últimos 1» (IA-448).** «En sus últimos 1 enfrentamientos…» (York – Crawley). No es falso, pero no se dice así: en cuatro muestras de la v4, siete crónicas lo escribieron, aunque sus instrucciones ya piden contar un solo enfrentamiento como ese partido (IA-418).

## Qué hace

- **IA-445 (`RESULT_GOALS`):** los goles que un equipo encajó o marcó en un resultado citado tienen que ser los de ese resultado. Si quien marca es el rival («el Dover le marcó tres goles», «…ante el Dover, que le marcó tres»), se lee desde el otro lado. Detrás de «ante», «con» o «contra» el rival no es quien marca, y con otra palabra en medio («…ante el Wolfsberger AC, donde marcó un gol») tampoco. No juzga los goles de un jugador ni las medias por partido.
- **IA-446 (`FIGURE_IN_RELATIVE`):** una cifra dicha en una frase que arranca con el nombre de un equipo («un Crawley Town que ha encajado 1,33», "a Crawley side that has conceded 1.33") es de ese equipo. Si es del otro y no suya, se rechaza, igual que en IA-433. «El ataque de York, que marcó 2,17», que es del York, pasa.
- **IA-447 (`POSSESSIVE_LEAD`):** «En sus…», «De sus…», "In their…" al empezar la frase se leen igual que «Su» o «Sus». Pasa si la propia frase nombra a su equipo («En sus últimos seis partidos, el Leicester ha ganado cuatro»).
- **IA-448 (`LAST_ONE`):** «sus últimos 1 enfrentamientos», "their last 1 meetings" se rechazan con ese motivo, para que el modelo cuente ese partido.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las cuatro frases: la del Torquay (IA-445), la del Crawley (IA-446) y las dos del Maccabi Netanya (por IA-434 e IA-423, que ahora leen «En sus…»). El código desplegado las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos):** ninguna de las 1.984 crónicas de lectores ni de las 65 v4 tiene una frase que estos controles rechacen.
  - IA-445: 6 frases dicen los goles de un resultado citado, y las 6 cuadran.
  - IA-446, IA-447 e IA-448: ninguna frase.
  - Son fallos nuevos de la v4, que escribe párrafos con los dos equipos. Los controles cuestan poco y no tocan lo que ya está bien.
- Una primera versión de IA-445 rechazaba dos frases ciertas de crónicas de lectores: «…y perdió 3-2 en casa con Aston Villa W, marcando 2 goles y recibiendo 3» y «…una derrota 5-1 como visitante ante el Wolfsberger AC, donde marcó un gol». Tomaba al rival nombrado justo antes como quien marcaba. Lo corregí antes del PR: ahora el rival solo cuenta como quien marca cuando es el sujeto.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello. Como ninguna crónica guardada tiene estas frases, el repaso de las crónicas a la vista no cambia nada.
