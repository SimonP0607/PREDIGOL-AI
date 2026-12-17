# IA-418 · La v4 dice «sus últimos» como lo leen sus comprobaciones

*Intelligence, 16-dic-2026. Solo la crónica v4, que se prueba en el laboratorio y los lectores no ven. La crónica de lectores (v3) no cambia, así que no se reescribe ninguna crónica suya por esto.*

## Qué pasaba

En las dos muestras v4 del laboratorio del 16-dic (48 partidos) se rechazaron 65 intentos del modelo. Los motivos que más se repetían eran del modelo leyendo a su manera lo que le da el código:

- **12 intentos en 10 partidos** contaban el registro de un equipo en un campo como todos sus partidos allí: «sus seis partidos como visitante». El registro es de sus **últimos** partidos allí; IA-386 rechaza esa frase.
- **11 intentos en 9 partidos** decían cuántas veces se han enfrentado: «se han enfrentado ocho veces». El cara a cara son los últimos enfrentamientos que PrediGol tiene, no todos; IA-381 la rechaza.
- **4 intentos en 3 partidos** hacían del cara a cara una causa: «…así que…». Es un dato que describe, no que explica.

Cada intento rechazado es una llamada más, y cuando la frase deja vacío un párrafo que la crónica necesita, se pierde la crónica: 2 de las 4 rechazadas de las dos muestras. Además, la segunda muestra tenía unas 10 frases que juntaban el registro en un campo con una cifra de todos los partidos, y se leían como si las dos fueran de ese campo.

## Qué hace

Las palabras con las que la v4 explica esos datos al modelo dicen lo que leen las comprobaciones:

- **Cara a cara:** «sus últimos [n] enfrentamientos», nunca «se han enfrentado [n] veces».
- **Registro en un campo:** «en sus últimos [n] partidos en casa», nunca «sus [n] partidos en casa». Y nunca en la misma frase que una cifra de todos los partidos (los goles de la forma, los goles esperados).
- **Párrafo del cara a cara:** del más reciente hacia atrás, y nunca como causa del partido de hoy.

No se quita ni se afloja ninguna comprobación.

## Medido (laboratorio, presupuesto del laboratorio, 16-dic)

Dos tandas A/B: los mismos partidos con la v4 desplegada y con esta, 48 partidos en total.

| | v4 desplegada | v4 con IA-418 |
| --- | --- | --- |
| Aceptadas | 43 de 48 (89,6 %) | **45 de 48 (93,8 %)** |
| Aceptadas al primer intento, sin quitar nada | 14 | **25** |
| Inválidas | 0 | 1 (2,1 %) |
| Llamadas al modelo | 99 | **83** (−16 %) |
| Coste | US$ 0,159 | US$ 0,131 |
| Intentos rechazados por «sus N partidos en casa» (IA-386) | 8 | **0** |
| Intentos rechazados por «se han enfrentado N veces» (IA-381) | 6 | **0** |
| Intentos rechazados por el cara a cara como causa | 3 | 4 |

- **Las dos puertas de la v4 se cumplen con esta:** al menos 90 % aceptadas y como mucho 3 % inválidas.
- **La inválida** es por una clave de más en la respuesta, que el modelo también añade con la v4 desplegada: ese mismo partido falló así en la tanda desplegada antes de salir bien. No viene de este cambio.
- **El cara a cara como causa** no baja con la frase nueva. Lo sigue parando su comprobación.
- **Leí a mano** las frases de registro en un campo y de cara a cara de las dos tandas nuevas. Todas dicen «sus últimos N», ninguna es falsa, y varias ya separan la cifra de todos los partidos con su propia cuenta: «…y en sus últimos 10 partidos promedia 1,09 goles esperados». Una sigue colgando los goles esperados del registro fuera de casa (Arminia Bielefeld); eso lo para IA-419.
- **Con un solo enfrentamiento**, la primera tanda escribió dos veces «En sus últimos 1 enfrentamientos…». La instrucción ya dice que entonces se cuenta ese partido y no la cuenta. En la segunda tanda no apareció ninguna.

## Despliegue

Sin interruptor ni migración. Cambia solo la instrucción de la v4. La prueba que fija su huella cambia a propósito.
