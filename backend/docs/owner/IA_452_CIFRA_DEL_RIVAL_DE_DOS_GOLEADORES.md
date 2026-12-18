# IA-452 · La cifra del equipo «al que se enfrentan» dos goleadores de equipos distintos

*Intelligence, 17-dic-2026. Sale de la duodécima muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de IA-449 a IA-451 (#905). La muestra dio 22 de 24 aceptadas (91,7 %; los 2 rechazos fueron justos) y 0 inválidas. En la lectura a mano de las 22, solo una tenía una frase falsa. Es un control común: vale para la crónica de lectores y para la v4.*

## Qué pasaba

«Conviene observar cómo Ștefan Baiaram y A. Cornelius, los dos goleadores recientes, se enfrentan a un equipo que ha encajado 1,67 goles por partido en sus últimos seis.» (Universitatea Craiova – FC Copenhagen.) Baiaram juega en el Craiova y Cornelius en el Copenhagen, así que cada uno se enfrenta al equipo del otro. El 1,67 es lo que encaja el propio Copenhagen; el Craiova encaja 1,17. La frase no nombra a ningún equipo, y IA-450 solo mira la defensa sin nombre en una frase que nombra a un equipo.

## Qué hace

- **Una frase sin equipos que cita goleadores (`FIGURE_OF_BOTH_FACED`):** se lee por el equipo de los goleadores que cita (`top_scorer`).
  - Si son de un solo equipo, la cifra de la defensa o el equipo al que se enfrentan sin nombrarlo es la del otro, igual que en IA-450: «Ștefan Baiaram… se enfrenta a una defensa que ha encajado 1,17» se rechaza (1,17 es del Craiova) y «…que ha encajado 1,67» pasa.
  - Si son de los dos equipos, cada uno se enfrenta al otro: una cifra de «el equipo al que se enfrentan» se rechaza, salvo que los dos equipos la tengan.
- La lista de IA-450 lee también los verbos en plural: «se enfrentan a», «se miden con», «chocan con», «reciben a», «visitan a».
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza la frase del Craiova y el código desplegado la deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos):** ninguna frase. De 1.989 crónicas de lectores y 65 v4, 291 frases citan a un goleador sin nombrar a ningún equipo. Solo una habla del equipo al que se enfrenta sin nombrarlo («Cameron Archer, con cinco goles en 815 minutos, se enfrenta a un equipo que recibe 0,83 goles por partido»), y la cifra es la de ese equipo: pasa.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello.
