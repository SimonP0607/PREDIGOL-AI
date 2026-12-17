# IA-442 a IA-444 · La sede de la vuelta, el rival inventado del próximo partido y el «último duelo» que no lo es

*Intelligence, 17-dic-2026. Salen de la novena muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de main (IA-427 a IA-439). La muestra pasó las dos puertas: 24 de 24 aceptadas y 0 inválidas. En la lectura a mano, 3 frases eran falsas. Son controles comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **La sede de la vuelta (IA-442).** «Es la final de la Primera Nacional, el partido de vuelta de la eliminatoria, disputado en el campo de Colon Santa Fe tras el empate 1-1 de la ida.» La vuelta se jugaba en el campo de Deportivo Madryn. IA-423 rechaza la sede de hoy en el campo del visitante, pero «la ida», dicha después de «tras», le hizo creer que la sede era la de la ida.
- **El rival del próximo partido (IA-444).** «Morecambe jugará después en campo de Spennymoor Town en 7 días.» El calendario dice cuándo, dónde y en qué competición es el próximo partido, nunca contra quién. El modelo tomó a Spennymoor Town de un resultado anterior.
- **El «último duelo» que no lo es (IA-443).** «El último duelo, hace más de 2 años en la 2. Bundesliga, lo ganó el Elversberg 4-2 en su campo; hace 21 meses, Hamburger SV y Elversberg empataron 0-0 en Hamburgo.» El último fue el 0-0. IA-381 solo miraba el «último» cuando la frase no citaba el enfrentamiento más reciente; esta citaba los dos.

## Qué hace

- **IA-442 (`AFTER_PAST`):** lo que viene detrás de la sede con «tras», «después de», "after" o "following" dice cuándo se juega el partido de hoy. No dice de qué partido es esa sede.
- **IA-443 (`LATEST_OF_SEVERAL`):** si la frase cita el último enfrentamiento y otros, el marcador de la parte de la frase que dice «el último» o «el más reciente» tiene que ser el del último. No lo juzga en «el más reciente antes de ese» ni en «el empate más reciente» o "the most recent win", que dicen otra cosa.
- **IA-444 (`NEXT_OPPONENT`):** una frase que cita el próximo partido de un equipo no puede nombrar a otro equipo que no sea uno de los dos de hoy ni esté en lo que cita.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las tres frases. El código desplegado las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos):**
  - IA-442 no rechaza ninguna frase.
  - IA-444 no rechaza ninguna (la crónica de lectores no recibe el próximo partido; de las 65 v4, 25 frases lo citan y ninguna nombra al rival).
  - IA-443 rechaza 23 frases de 13 crónicas de lectores (de 1.973) y 2 de 1 v4. Leídas una a una, todas llaman «último» a un enfrentamiento que no lo es: «El encuentro más reciente fue una victoria 3-0 del City… hace 8 meses, y antes el City ganó 1-0… hace 7 meses»; «El último duelo fue un 1-1… hace 7 meses, y antes Nice venció 3-0… hace 4 meses».
  - Una primera versión rechazaba además dos frases ciertas («…and the most recent meeting before that ended 1-1» y «…y el empate más reciente fue 1-1»). Lo corregí antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello. El repaso de las crónicas a la vista quitará esas frases de las que las tengan.
