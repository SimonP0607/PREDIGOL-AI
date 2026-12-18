# IA-420 · La cifra unida al registro con «y», y el «primer enfrentamiento» de dos que ya se enfrentaron

*Intelligence, 16-dic-2026. Sale de leer a mano cuatro crónicas de lectores de hoy (Enppi – El Geish, AL Masry – Ghazl El Mehalla, Mardin 1969 – Sarıyer y Badalona II – Espanyol II) contra sus datos. Son reglas del código: valen para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

**1. La cifra de todos los partidos unida al registro de un campo con «y».**

«En casa ha ganado tres de sus seis últimos partidos, con empates 1 y derrotas 2, **y genera 1,6 goles esperados por partido frente a 1,32 concedidos**», del Enppi. El 1,6 y el 1,32 son de sus últimos seis partidos con el dato, en los dos campos. El «en casa» del principio manda sobre los dos verbos, así que el lector los toma por los de casa.

Es el mismo error que corrige IA-419, pero con la cifra unida con «, y genera / promedia…» en vez de con «, con».

**2. El «primer enfrentamiento» de dos equipos que ya se enfrentaron.**

- «Es el primer enfrentamiento registrado entre ambos equipos en los datos disponibles», del Badalona II – Espanyol II: el cara a cara tiene un partido de hace cuatro meses (0-2).
- «Es el primer enfrentamiento entre ambos clubes que muestran los registros disponibles, tras un amistoso que ganó el Fenerbahçe»: la frase se contradice a sí misma.

El modelo lee un cara a cara de **un** partido como si no hubiera ninguno.

## Qué hace

1. **La cifra unida con «, y» + verbo** («, y genera», «, y promedia», "and averages"…) se juzga igual que con «, con». Se rechaza si es una de las cifras citadas de todos los partidos, va detrás del registro de un campo y no lleva cuenta propia.
   - Solo con el verbo justo detrás de «, y»: «…, y en sus últimos 10 partidos genera 1,8 goles esperados y concede 2,04» dice su cuenta antes del verbo y se queda.
2. **«Primer enfrentamiento», «nunca se han enfrentado»** ("first meeting", "never met") se rechaza cuando la historia tiene cara a cara o un enfrentamiento.
   - Se queda el primero de otra cosa dicho en la misma frase: «de la temporada», «en la fase de grupos», "this season".
   - Si de verdad nunca se enfrentaron (sin cara a cara en los datos), no se toca.

## Medido (solo lectura, 14 días de crónicas guardadas, 2 a 16-dic)

- **La cifra unida con «y»:** 13 frases más de lectores, todas falsas, además de las 18 de IA-419. Otras 2 ya las quitaba otra comprobación.
- **El primer enfrentamiento:** 6 frases en 4 crónicas, todas falsas. Las tres con «de la temporada» o «en la fase de grupos» se quedan.
- **Con el repaso de hoy:**
  - las 8 crónicas desde el 4-dic que no se retiran por otras razones se conservan sin la frase;
  - las 3 que saldrían retiradas (del 5 y el 9-dic) ya lo estarían con el código desplegado.
- **v4:** ninguna en las 65 guardadas.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo.

- Las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo, y la frase se quita con el rescate de IA-264.
- Para UX no cambia nada de forma.
