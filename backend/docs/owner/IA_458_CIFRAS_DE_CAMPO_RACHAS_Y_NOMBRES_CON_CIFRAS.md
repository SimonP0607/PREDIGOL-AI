# IA-458 a IA-462 · Las cifras de todos los partidos contadas de un campo, las rachas sin número y los nombres con cifras

*Intelligence, 17-dic-2026. Salen de la lectura a mano de la tanda del laboratorio con el código de IA-453 a IA-457 (#907): los mismos 24 partidos de la decimotercera muestra, 23 aceptadas y 0 inválidas. En 4 de las 23 quedaba una frase falsa: errores ya conocidos, dichos con palabras que los controles no leían. Son controles comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **«En esos cinco» (IA-458).** «En sus últimos cinco partidos como visitante el Egnatia ha empatado tres y perdido dos, sin victorias; sus goles esperados son 1,36 a favor y 1,20 en contra por partido en esos cinco.» Los goles esperados son de sus cinco partidos con estadísticas, en cualquier campo. IA-419 tomaba «en esos cinco» como la cuenta propia de la cifra.
- **«Su serie de derrotas» (IA-459).** «Dulwich Hamlet busca cortar su serie de derrotas…». Sus dos últimos partidos fueron un empate y una derrota. IA-412 lee las rachas sin número dichas con verbo («no ha ganado en sus últimos partidos»), no con un nombre.
- **«La solidez en casa que lo ha llevado a 10 partidos sin perder» (IA-460).** Los diez partidos sin perder de Bursaspor son de todos los campos; en casa ha jugado cuatro. IA-417 lee «la solidez en casa, con N partidos sin perder», con coma y «con», no con «que lo ha llevado a».
- **«Que acumula como local» (IA-461).** «Conviene observar si Nyiregyhaza logra reducir los 2,33 goles encajados por partido que acumula como local.» El 2,33 es de todos sus partidos. IA-415 lee el campo justo después de la cifra, no detrás de «que acumula».
- **Las cifras del nombre de un rival (IA-462).** Una frase de los resultados de Grasshoppers se quitó por «numbers not in what it cites: 1893»: el FC Basel 1893 al que ganó 2-1, nombrado con otras palabras («el Basilea 1893»). IA-439 solo dejaba decir las cifras del nombre de los dos equipos de hoy.

## Qué hace

- **IA-458:** una cifra de todos los partidos dicha «en esos [N]» / "in those [N]" detrás del registro de un campo que la frase cita, sin número o con el del registro, se rechaza: «esos» son los partidos de ese campo.
- **IA-459:** una racha dicha con un nombre y sin número («su serie de derrotas», «una racha de victorias», "their losing run") son dos partidos como mínimo, y se juzga como IA-412 juzga «no ha ganado en sus últimos partidos».
- **IA-460:** «que lo ha llevado a», «que le ha permitido sumar», "that has taken them to" unen el campo y la racha como la coma y «con» de IA-417.
- **IA-461:** el campo dicho detrás de «que acumula», «que suma», «que encaja», "that they have conceded" es el de la cifra, como en IA-415.
- **IA-462:** las cifras del nombre de un equipo que nombra un dato citado (el rival de un resultado, los equipos de un enfrentamiento) se pueden decir.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las cuatro frases y el código desplegado las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos; 1.991 de lectores y 65 v4):**
  - IA-458: 6 frases de 4 crónicas de lectores, todas falsas. Por ejemplo, «Lazio ganó 4 de sus últimos 6 partidos en casa y no perdió ninguno, con un promedio de 2,67 goles a favor por partido en esos encuentros», cuando el 2,67 es de todos sus partidos.
  - IA-459: 9 frases de 8 crónicas (6 de lectores y 2 v4) que ningún dato citado sostiene. Por ejemplo, «Troyes comes in on a run of defeats: it lost 4-1 at Nice away, then beat Le Havre 3-1 at home…», con una victoria entre medias, o «Karlsruher SC… su racha de derrotas en casa, donde ha ganado dos de sus últimos cuatro partidos».
  - IA-460 e IA-461: ninguna frase.
  - IA-462 solo deja de rechazar.
- Una primera versión de IA-459 rechazaba frases ciertas: negadas («sus resultados recientes no muestran una racha de victorias», «Ninguno de los dos llega con una racha de victorias»), de un rival sin nombre ("against a side on a winning run"), con demostrativo («antes de esa racha») o de una lista («una secuencia de victorias, empates y derrotas»). Lo corregí antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Va encima de #907.
