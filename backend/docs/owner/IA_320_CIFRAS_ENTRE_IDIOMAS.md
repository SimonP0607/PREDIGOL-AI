# IA-320 · «Los dos equipos» y «veintidós» ya no se leen como cifras distintas entre el español y el inglés (7-dic-2026)

**Qué pasaba.** La crónica de lectores se escribe en español y en inglés, y cada frase debe decir las mismas cifras en los dos idiomas. Si el inglés dice otras cifras que el español, la frase se quita. Si quitarla deja un párrafo vacío o se pierde más de un tercio de la crónica, la crónica entera se rechaza.

**Medido (solo lectura, crónicas v3 de lectores desde el 4-dic, cuando empezó el rescate de frases de IA-264, hasta el 7-dic a las 05:05 UTC).**

- 100 de las 538 crónicas aceptadas (19 %) perdieron al menos una frase por este motivo: 111 frases. En 23, la frase perdida era la primera del resumen, la que presenta el partido.
- Hubo 34 partidos sin crónica antes del pitido. En 7, este motivo estaba entre los fallos de la última crónica intentada, y en 2 era el único.
- Antes del rescate de frases, una sola frase así rechazaba la crónica entera: en 7 días, 27 partidos se quedaron sin crónica solo por esto. Casi todos son anteriores al 4-dic.

**Por qué, comprobado.** El texto rechazado solo guarda la frase en inglés, así que repetí 30 de esos partidos en el LAB (presupuesto de investigación, US$ 0,105) y guardé los dos idiomas de cada par rechazado. De 15 pares:

| Qué pasaba | Pares | Ejemplo |
| --- | --- | --- |
| Dicen lo mismo y la comparación lo leía mal | 6 | «Ambos equipos se enfrentaron…» / «The two sides met…»; «hace veintidós meses» / «twenty-two months ago»; «decimonoveno» / «19th» |
| Un idioma repite una cifra («seis partidos… sus últimos seis») | 3 | Rennes, Lecce |
| Un idioma dice una cifra que el otro no dice | 5 | «a seis puntos de las plazas internacionales» / «playing to stay clear of the drop» |
| Error real dentro de la frase | 1 | El inglés enumera seis resultados que no suman lo que dice después |

**Qué cambia.** Solo la comparación entre idiomas, en dos casos de la primera fila:

1. «the two sides / teams / clubs», «between the two» (al final de la frase), «the two drew / met / have…» y «los dos equipos / clubes», «entre los dos» se leen como «ambos» y «both»: los dos equipos del partido, no una cantidad. «Ambos» y «both» ya no se contaban (IA-032).
2. Un número del 21 al 99 escrito en palabras es un solo número: «veintidós» = «twenty-two» = 22. Antes el inglés contaba un 20 y un 2, y el español nada.
3. Lo mismo al comprobar cada idioma contra sus datos. «twenty-three months ago» se leía como un «three» que ningún dato tiene y la frase se quitaba («numbers not in what it cites: three»); ahora es un 23, que se comprueba contra el partido citado. En 7 días no hay ninguna frase aceptada con un número así en palabras, así que esto no puede quitar ninguna que hoy pase.

**Comprobado.**

- En el LAB, IA-320 recupera 5 de los 15 pares.
- Repetido sobre los 9.146 pares de frases de las 666 crónicas aceptadas en 7 días que `main` da por iguales: IA-320 no cambia ninguno.
- En las 274 frases rechazadas de 7 días, 40 tienen en inglés una de estas dos formas. Es un techo de lo que puede recuperar, porque no se guarda el español.

**Lo que no cambia.**

- «Los dos partidos», «the two meetings», «los dos primeros» y «the two leaders» siguen contando como dos.
- Una cifra distinta, una cifra dicha en un solo idioma o una repetida siguen rechazándose.
- No toqué los ordinales («decimonoveno» / «19th»). Contarlos rompía 32 pares aceptados: «Segunda División», «segunda vuelta» frente a «second leg», un puesto dicho en un idioma solo.
- Tampoco toqué las repeticiones. Compararlas sin contar cuántas veces aparece cada cifra salvaría 3 pares, pero dejaría pasar un «2-2» frente a un «2-0» y el error de la última fila.
- Cada idioma sigue comprobando sus propias cifras contra los datos que cita.
