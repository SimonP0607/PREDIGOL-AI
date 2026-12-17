# IA-453 a IA-457 · Un solo enfrentamiento, el rival del próximo partido, el anfitrión y el «único partido» de una final

*Intelligence, 17-dic-2026. Salen de la decimotercera muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de #906 (hasta IA-452). La muestra dio 18 de 24 aceptadas (75 %) y 1 inválida (4,2 %); el código desplegado, 20 de 24 (83,3 %) y 0. En la lectura a mano de las 18, 4 tenían frases falsas. IA-453 cambia la entrada y las palabras de la v4 (solo laboratorio y sombra); IA-454 a IA-457 son controles comunes, para la crónica de lectores y para la v4.*

## Qué pasaba

- **Un solo enfrentamiento (IA-453).** Los dos partidos con un cara a cara de un solo enfrentamiento (Bengaluru – East Bengal II y AFC Hornchurch – Harrogate Town) se rechazaron en los dos brazos, intento tras intento, por «En sus últimos 1 enfrentamientos…» / "In their last 1 meetings…". La v4 le da al modelo la cuenta con «en sus últimos [n] enfrentamientos», y el modelo la rellenaba con 1. Lo hacía aunque las mismas palabras le pedían contar ese partido, y aunque IA-448 rechazaba la frase con ese motivo. Además, el rechazo que llegaba primero era «numbers not in what it cites: 1», que no le decía por qué.
- **El rival del próximo partido (IA-454).** «Baladiyyat Al Mehalla visitan después al El Seka El Hadid seis días después de este partido» y «Después, Bursaspor jugará como visitante ante Ümraniyespor en la Türkiye Kupası dentro de 4 días». El calendario no dice contra quién juega nadie, y los dos próximos partidos de Bursaspor y Ümraniyespor son fuera de casa: no pueden enfrentarse. IA-444 no miraba los nombres de los dos equipos de hoy.
- **El anfitrión (IA-455).** «Es la vuelta de la final de la Copa Colombia, con América de Cali como anfitrión tras ganar la ida 1-0 en su estadio». La vuelta se juega en el campo de Once Caldas.
- **El «único partido» de una final (IA-456).** «La final se juega como partido de vuelta de la eliminatoria, y es el único partido de la final» (Deportivo Madryn – Colón). La ida fue 1-1, y al modelo se le dice que la final no es un partido único.
- **«Ambos empatan con frecuencia» (IA-457).** «Ambos equipos han empatado con frecuencia recientemente…», de un Baladiyyat Al Mehalla sin ningún empate en sus últimos seis. La misma crónica decía «no empató ninguno».

## Qué hace

- **IA-453 (v4):** con el enfrentamiento entre los datos, la cuenta de uno solo no se le envía al modelo y el párrafo del cara a cara tiene una sola frase. Las palabras de la v4 para un enfrentamiento dicen «el único enfrentamiento entre ambos» / "their only meeting" cuando es el único que tiene. Ya no le enseñan la frase mala como ejemplo, porque el modelo la copiaba. En los controles comunes, IA-448 lee también el singular («En su último 1 enfrentamiento», "In their last 1 meeting") y va antes que el control de números.
- **IA-454:** en una frase que cita el próximo partido, se rechaza uno de los equipos de hoy nombrado justo detrás de palabras de rival («ante», «contra», «visita al», «recibe a»; "against", "away to"). Tiene que ser en una parte de la frase que habla de lo que viene después («después», «jugará», «dentro de»; "next", "will"). No se rechaza si antes habla de hoy («hoy», «este partido»).
- **IA-455:** «como anfitrión», "as hosts" justo detrás del equipo visitante es el anfitrión de hoy. No cuenta si esa parte de la frase habla de otro partido, y lo que va detrás de «tras» no se lee con él, igual que en IA-442.
- **IA-456:** en la entradilla, «el único partido de la final / de la eliminatoria», "the only match of the final", dicen que la ronda se decide en un partido. Se rechaza cuando no es así, como las demás formas de IA-344.
- **IA-457:** un resultado dicho como frecuente de los dos equipos («ambos equipos han empatado con frecuencia», "both sides have drawn often") pide al menos dos en la forma de cada uno.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las seis frases falsas (la de Madryn con las dos formas de citar). Deja pasar las frases ciertas del próximo partido de Prachuap y del Maccabi Haifa. El código desplegado deja pasar las seis.
- **IA-453 en el laboratorio, con los mismos 24 partidos:** con la cuenta fuera, Bengaluru – East Bengal II se acepta («En su último enfrentamiento, hace ocho meses…, empataron 3-3 en el campo del East Bengal II»). Pero Fatih Karagümrük – Bodrum, también con un solo enfrentamiento, escribió una segunda frase con «sus últimos 1 enfrentamientos», y Nyiregyhaza – Vasas una que no dice nada («Ese resultado es el único que se conoce…»). De ahí el párrafo de una sola frase.
- **Con todo el lote, los mismos 24 partidos (laboratorio, US$ 0,07):** 23 de 24 aceptadas (95,8 %) y 0 inválidas. Con el código de #906 habían sido 18 (75 %) y 1 inválida, y con el desplegado, 20 (83,3 %). Desaparecen las seis frases falsas. En la lectura a mano de las 23 quedan 4 frases falsas de tipos ya conocidos, dichas con otras palabras («en esos cinco» con los goles esperados detrás del registro fuera, «su serie de derrotas» de una sola derrota, «la solidez en casa que lo ha llevado a 10 partidos sin perder» de diez de todos los campos, «los 2,33 goles encajados por partido que acumula como local» de todos los partidos). Van en el lote siguiente.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos):** ninguna frase de 1.991 crónicas de lectores y 65 v4. «como anfitrión» o "as hosts" salen 23 veces, siempre del equipo de casa.

## Despliegue

Sin interruptor ni migración. IA-453 cambia la entrada y las instrucciones de la v4 (solo laboratorio y sombra), así que en la sombra se reescribirán las v4 de los partidos con un solo enfrentamiento; la crónica de lectores no cambia. IA-454 a IA-457 no cambian la entrada de ningún modelo.
