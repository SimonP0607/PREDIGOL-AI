# IA-427 · Rachas con número, cuentas colgadas de un campo, letras del código y cuentas de resultados

*Intelligence, 17-dic-2026. Sale de leer a mano la muestra v4 de control del 16-dic (23:55 UTC) y de repasar 14 días de crónicas guardadas. Son reglas del código (IA-427 a IA-431): valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

- **IA-427, una racha de todos los campos dicha con su número.** «Las cifras de forma muestran a El Dakhleya sin ganar en sus últimos seis partidos», de un equipo que ganó uno de esos seis; «Peterborough no gana desde hace seis partidos, con una sola victoria en sus últimos seis»; «Lyon … no gana desde hace dos encuentros», cuando ganó el último. Ningún control leía la racha con su número: IA-385 lee la que va con verbo («no gana en sus últimos seis») e IA-412 la que no lleva número.
- **IA-428, una cuenta colgada de la forma de jugar en un campo.** «El momento fuera de casa de Vitesse ha sido flojo, con cinco derrotas en sus últimos seis partidos»: las cinco derrotas son de todos los campos; fuera tiene una victoria, un empate y tres derrotas en cinco. Y «…mantiene su buen rendimiento en casa, con su racha de diez partidos sin perder» (AFC Telford): los diez son de todos los campos; en casa, dos victorias y dos empates en cuatro. IA-417 leía esta segunda forma, pero no con «su» delante de la racha.
- **IA-429, las letras del código en español.** «la secuencia L, W, L, D, L, W» (Viktoria Köln), «Leeds llega con resultados DLWWWL»: son letras de palabras inglesas (W gana, D empata, L pierde), y un lector en español lee la D como «derrota».
- **IA-430, una lista de resultados que no cuadra.** «Helmond Sport llega con dos victorias, un empate y cuatro derrotas en sus últimos seis partidos» (siete resultados para seis partidos), «Al Taawon llega con una victoria, dos empates y dos derrotas en sus últimos seis» (ganó dos), «una secuencia de una victoria, un empate, tres derrotas y dos victorias» (Itesalat, en la muestra). IA-330 solo miraba la cuenta pegada a «en sus últimos seis» (las «cuatro derrotas»), no el resto de la lista.
- **IA-431, una cuenta dicha después de su número de partidos.** «La forma en casa de Stellenbosch en sus últimos 6 partidos muestra solo una victoria» (muestra v4 de las 17:00): tiene dos victorias en sus últimos seis y dos en sus últimos cinco en casa. IA-330 lee la cuenta dicha antes de «en sus últimos N», no después.

## Qué hace

- **IA-427:** una racha con número se acepta solo si la forma o los últimos resultados que cita la frase la dan, o si cita una racha de ese tipo de al menos ese número de partidos. No se juzga la racha en un campo (la leen IA-359, IA-417 e IA-425), en una competición («…de liga»), negada («no ha tenido una racha sin ganar…»), de los dos equipos, de «un rival que…», ni una cuenta («una sola actuación sin perder en sus últimos seis»).
- **IA-428:** la cuenta que sigue a «el momento (el rendimiento, la forma…) en casa o fuera de X, ha sido flojo, con…» se juzga con el registro de ese campo, como IA-384 juzga «tres victorias en sus últimos cinco partidos en casa». En inglés, "their away form has been poor, with…". IA-417 acepta ahora «su» delante de la racha.
- **IA-429:** en español se rechaza la frase que muestra tres o más letras del código. En inglés, "WWDLW" es como se escribe la forma, y se deja.
- **IA-430:** cada cuenta de la lista se juzga con su número de partidos, dicho justo después («…en sus últimos seis») o abriendo la lista («Los últimos seis resultados de X son…»). Una lista que nombra cada resultado una vez es una cuenta: cada número tiene que ser el de esos resultados. Una que repite un resultado es la secuencia en orden («una victoria, una derrota, un empate, dos victorias y una derrota»): tiene que ser la de verdad, de la más antigua a la última o al revés. Una lista de más resultados que partidos no se acepta nunca.
- **IA-431:** la cuenta que sigue a «en sus últimos N» con un verbo que la tiene («muestra», «suma», «tiene», "have") o con una coma se juzga igual: con los últimos N resultados o, si la frase nombra el campo, con el registro de ese campo. «…, el más reciente una derrota 0-1» es un partido, no una cuenta, y no se juzga.

## Medido (solo lectura, crónicas guardadas del 2 al 16-dic)

- **Lectores (v3), 1.975 crónicas:**
  - IA-427: 22 frases de 15 crónicas (11 en español y su inglés). 20 son falsas (14 crónicas). Las otras 2 (San Lorenzo, «sin perder en sus últimos 5») son ciertas, pero la frase solo cita dos resultados: se quitan igual, como hace IA-385 con una racha que no cita los datos que la dan.
  - IA-428: ninguna frase.
  - IA-429: 21 frases en español de 12 crónicas; la última, del 12-dic.
  - IA-430: 32 frases de 18 crónicas, todas falsas o sin sentido: 7 crónicas dicen más resultados que partidos, 1 da una secuencia de tres resultados para seis partidos y 10 cambian algún número de la lista.
  - IA-431: 2 frases: «en sus últimos seis partidos suma una victoria menos que ninguna» (no ganó ninguno) y «en sus últimos cinco encuentros solo ha sumado un empate», que cita el registro fuera de casa. Una primera versión tomaba por cuenta «el más reciente una derrota 0-1» y quitaba 67 frases ciertas; se corrigió antes del PR.
  - Si se repasaran hoy las crónicas a la vista: 7 que se quedaban quitando alguna frase pasan a retirarse y escribirse de nuevo en su turno, y 2 que se quedaban enteras pierden una frase.
- **v4, 65 guardadas:** IA-429 en 17 crónicas (28 frases); IA-430 en 1 (Chonburi, una secuencia que no es la suya); IA-427, IA-428 e IA-431, ninguna. Las secuencias bien contadas de la v4 (Middlesbrough, Derby, Cardiff) se quedan.
- **Muestra v4 del 16-dic (23:55 UTC):** se rechazan las cuatro frases falsas: El Dakhleya, Vitesse, AFC Telford e Itesalat.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Para UX no cambia nada de forma.
