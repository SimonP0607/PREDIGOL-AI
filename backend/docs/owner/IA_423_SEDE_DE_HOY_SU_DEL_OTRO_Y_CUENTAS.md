# IA-423 · La sede del partido de hoy, el «su» del otro equipo y las cuentas junto a un registro

*Intelligence, 16-dic-2026. Sale de leer a mano las 23 crónicas de la muestra completa de la v4 en el laboratorio (17:00 UTC, con IA-417 a IA-420 desplegados). Son reglas del código: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

**1. La sede del partido de hoy, contada al revés.** En la final de la Primera A (vuelta en el campo de Bucaramanga):

- «Es la final de vuelta de la Primera A Clausura, disputada en el campo de Santa Fe, donde Bucaramanga ganó la ida 2-0 en el campo de Santa Fe»;
- «La ventaja de 2-0 de Bucaramanga obliga a Santa Fe a responder en su propio campo en el partido decisivo».

IA-357 leía la oración entera, y la ida que se cuenta en ella («donde Bucaramanga ganó la ida») hacía pasar el campo por el de un partido ya jugado. La segunda frase no nombra el campo por su dueño.

**2. Una cuenta de todos los partidos junto a un registro en un campo.** «…frente a un Bishop's Stortford que llega con dos derrotas en sus últimos tres partidos»: sus tres últimos fueron empate, derrota y victoria. La racha y el registro en un campo comparten la ficha del equipo, así que al citar la racha se citaba el registro, e IA-330 dejaba la frase entera sin juzgar.

**3. El «su» del otro equipo.** «Amed lleva cuatro partidos sin perder… Su último resultado fue una victoria 3-1 en casa ante Konyaspor…»: es de Göztepe, que no se nombra en todo el párrafo. IA-417 solo lo miraba cuando se quitaba una frase.

**4. Frases sobre PrediGol o sobre el texto.** «Ese es el único enfrentamiento de la serie reciente que dispone PrediGol…» (sale de las palabras de IA-418) y «…ambos expuestos arriba».

## Qué hace

1. **La sede de hoy:** un campo del visitante dicho entre sus propias comas con un verbo del partido de hoy («disputada», «se juega», "played"), sin palabra de otro partido en ese trozo ni en el anterior, es el de hoy y se rechaza. También se rechaza que el visitante juegue hoy «en su propio campo» ("on their own ground").
   - Se quedan «La ida, disputada en el estadio de Santa Fe, la ganó Bucaramanga 2-0», «…hace dos meses, terminó 2-1» y la vuelta de una ida.
2. **Las cuentas junto a un registro:** IA-330 juzga también una frase que cita el registro de un campo. Solo se salta la cuenta que se dice de un campo («allí», «como local», "at this venue"), mirada en su propio predicado; esa es de IA-384.
3. **El «su» del otro equipo:** se rechaza donde esté, en los párrafos que hablan de los dos equipos, cuando el último equipo nombrado antes es el otro.
4. **v4:** una frase que nombra a PrediGol o remite al texto («expuestos arriba», "set out above") se rechaza.

## Medido (solo lectura, crónicas guardadas del 2 al 16-dic)

- **Lectores (v3), 1.972 crónicas:** 11 frases de 6 crónicas, todas cuentas de todos los partidos falsas o sin dato:
  - «El Paderborn tiene una victoria en sus últimos seis partidos», con dos;
  - «Al Shahaniya ha perdido cuatro de sus últimos cinco», con tres;
  - «Auckland llega con… 2 victorias, 2 empates y 2 derrotas en sus últimos seis encuentros», que es su registro en casa y no su forma.

  Ninguna frase de la sede de hoy ni del «su» del otro equipo.
- **Con el repaso:**
  - 3 crónicas pierden la frase y se conservan.
  - 2 se retiran con o sin el cambio.
  - Se retira 1 más: Maritimo, del 16-dic, que decía "with one win in their last six: a 0-0 draw". Se vuelve a escribir en su turno.
- **v4, 65 guardadas:** 1 «su» del otro equipo (5-dic): «Su último resultado fue un empate 4-4 como visitante ante el Mirandés…», del visitante, justo después de una frase del local.
- **Muestra del laboratorio de hoy, repetida con sus datos en el servidor:** se rechazan las dos frases de la sede de la final, la cuenta de Bishop's Stortford y las dos frases sobre PrediGol y el texto. El «su» de Göztepe tiene la misma forma que la prueba unitaria.
- Una primera versión rechazaba tres cuentas ciertas en un campo de la v4 («el rendimiento local de Reading, con 2 victorias en sus últimos 4 partidos allí», "their home record… at this venue"). Se corrigió antes del PR leyendo el campo en el predicado de la cuenta.

## Pendiente (no lo trata este cambio)

- «La forma en casa de Stellenbosch en sus últimos 6 partidos muestra solo una victoria»: la cuenta va después de «en sus últimos 6».
- «tras perder sus dos últimos partidos en casa»: una racha en infinitivo.
- «Informaciones contradictorias» sin nada que se contradiga.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones.

- Las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo.
- Para UX no cambia nada de forma.
