# IA-427 · Rachas con número, cuentas colgadas de un campo y letras del código

*Intelligence, 17-dic-2026. Sale de leer a mano la muestra v4 de control del 16-dic (23:55 UTC) y de repasar 14 días de crónicas guardadas. Son reglas del código (IA-427, IA-428 e IA-429): valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

- **IA-427, una racha de todos los campos dicha con su número.** «Las cifras de forma muestran a El Dakhleya sin ganar en sus últimos seis partidos», de un equipo que ganó uno de esos seis; «Peterborough no gana desde hace seis partidos, con una sola victoria en sus últimos seis»; «Lyon … no gana desde hace dos encuentros», cuando ganó el último. Ningún control leía la racha con su número: IA-385 lee la que va con verbo («no gana en sus últimos seis») e IA-412 la que no lleva número.
- **IA-428, una cuenta colgada de la forma de jugar en un campo.** «El momento fuera de casa de Vitesse ha sido flojo, con cinco derrotas en sus últimos seis partidos»: las cinco derrotas son de todos los campos; fuera tiene una victoria, un empate y tres derrotas en cinco. Y «…mantiene su buen rendimiento en casa, con su racha de diez partidos sin perder» (AFC Telford): los diez son de todos los campos; en casa, dos victorias y dos empates en cuatro. IA-417 leía esta segunda forma, pero no con «su» delante de la racha.
- **IA-429, las letras del código en español.** «la secuencia L, W, L, D, L, W» (Viktoria Köln), «Leeds llega con resultados DLWWWL»: son letras de palabras inglesas (W gana, D empata, L pierde), y un lector en español lee la D como «derrota».

## Qué hace

- **IA-427:** una racha con número se acepta solo si la forma o los últimos resultados que cita la frase la dan, o si cita una racha de ese tipo de al menos ese número de partidos. No se juzga la racha en un campo (la leen IA-359, IA-417 e IA-425), en una competición («…de liga»), negada («no ha tenido una racha sin ganar…»), de los dos equipos, de «un rival que…», ni una cuenta («una sola actuación sin perder en sus últimos seis»).
- **IA-428:** la cuenta que sigue a «el momento (el rendimiento, la forma…) en casa o fuera de X, ha sido flojo, con…» se juzga con el registro de ese campo, como IA-384 juzga «tres victorias en sus últimos cinco partidos en casa». En inglés, "their away form has been poor, with…". IA-417 acepta ahora «su» delante de la racha.
- **IA-429:** en español se rechaza la frase que muestra tres o más letras del código. En inglés, "WWDLW" es como se escribe la forma, y se deja.

## Medido (solo lectura, crónicas guardadas del 2 al 16-dic)

- **Lectores (v3), 1.975 crónicas:**
  - IA-427: 22 frases de 15 crónicas (11 en español y su inglés). 20 son falsas (14 crónicas). Las otras 2 (San Lorenzo, «sin perder en sus últimos 5») son ciertas, pero la frase solo cita dos resultados: se quitan igual, como hace IA-385 con una racha que no cita los datos que la dan.
  - IA-428: ninguna frase.
  - IA-429: 21 frases en español de 12 crónicas; la última, del 12-dic.
  - Si se repasaran hoy las crónicas a la vista: 7 que se quedaban quitando alguna frase pasan a retirarse y escribirse de nuevo en su turno, y 2 que se quedaban enteras pierden una frase.
- **v4, 65 guardadas:** IA-429 en 17 crónicas (28 frases); IA-427 e IA-428, ninguna.
- **Muestra v4 del 16-dic (23:55 UTC):** se rechazan las frases falsas de El Dakhleya, Vitesse y AFC Telford. Queda la de Itesalat («una secuencia de una victoria, un empate, tres derrotas y dos victorias»: siete resultados para seis partidos), un caso que no aparece en las crónicas guardadas.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Para UX no cambia nada de forma.
