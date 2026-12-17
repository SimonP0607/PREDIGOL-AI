# IA-435 a IA-437 · «1,0 gol» de un campo, las letras de la forma y el puesto inventado de un jugador

*Intelligence, 17-dic-2026. Salen de la octava muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de main (IA-427 a IA-434). Son controles comunes: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

- **«1,0 gol» de un campo (IA-435).** «…frente a un Osijek que ha promediado 1,0 gol por partido como visitante»: el 1,0 son sus goles de todos los partidos, no los de fuera. IA-415 ya rechazaba esa frase con «goles», pero no leía el singular «gol» («goal» en inglés), y el modelo lo escribe así cuando la cifra es 1,0.
- **Las letras de la forma (IA-436).** IA-429 quitó las letras inglesas (W, D, L). El modelo pasó a escribir letras en español o mezcladas: «una secuencia de GGPPGG», «la secuencia L G G G P G», «V D E D V E». En 14 días hay 25 frases así (15 de lectores y 10 de las 65 v4), y en 11 la secuencia no es la del equipo o mezcla letras: una «D» puede ser derrota o empate («draw»), según quién la lea.
- **El puesto inventado de un jugador (IA-437).** El proveedor da de cada baja el nombre, el estado y el motivo, nunca la posición. El modelo la adivina por el nombre y a menudo se equivoca: «La condición física de N. Mujakic marcará el centro del campo y la defensa del Erzurumspor FK», «…el ataque de Cardiff podría perder a uno de sus jugadores clave» (de un defensa), «su defensa clave F. Downes» (un centrocampista), «Portsmouth no cuenta con Swanson y Meghoma, lo que puede pesar en su ataque» (Swanson es lateral).

## Qué hace

- **IA-435:** IA-415 lee también «gol», «gol esperado» y «goal».
- **IA-436 (`LETTER_RUN`):** en español no se muestra ninguna serie de letras de la forma: ni W, D y L ni G, E y P, solas o mezcladas. La forma se dice con palabras, y esas las juzga IA-430 en orden.
- **IA-437 (`PLAYER_PLACE`, `_player_place_problem`):** una frase que cita una baja y nombra una línea o una posición (`PITCH_WORDS`: el ataque, la defensa, el centro del campo, «ofensivo», portero, lateral…) se rechaza. No se rechaza si la línea es del otro equipo («el ataque de Wrexham… frente a un Norwich sin Schwartau»), si la frase cita una noticia, que puede decirlo en su idioma («según Sport.fr, Belazzoug figura como portero»), ni si es el ataque de un equipo que pierde a su goleador citado.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás (IA-264, IA-413 e IA-417).

## Medido

- **En la muestra del laboratorio:** con sus datos de verdad, en el servidor, la rama rechaza las tres frases falsas (Osijek, Mujakic y la de Ozdemir en el Alanyaspor); el paquete desplegado deja pasar la de Osijek.
- **En las crónicas guardadas del 3 al 16-dic (solo lectura, con sus datos reconstruidos):**

| | Lectores (1.931) | v4 (65) |
|---|---|---|
| IA-435, «gol» de un campo | 0 | 0 |
| IA-436, letras de la forma | 15 frases de 10 crónicas | 10 frases de 6 |
| IA-437, puesto de una baja | 16 frases de 9 crónicas | 15 frases de 6 |

- Las frases de IA-437, leídas una a una: todas dan a un jugador de baja una línea o una posición que ningún dato da. Varias son falsas en la realidad (Swanson, Osho, Downes, Mitchell como atacante). Las 8 que citan una noticia se quedan.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello. El repaso de las crónicas a la vista quitará esas frases de las que estén publicadas. Para UX no cambia nada.
