# IA-674 · El informe de aprendizaje de los lunes

**Estado (1-ene-2027): en producción desde el 31 de diciembre.** Es la segunda mitad de su quinta decisión del octavo eje. El primero llega el lunes 4 de enero a las 7:15 de la mañana, a su Telegram, dos semanas antes de la fecha prometida. No gasta: lo arma el código y ningún modelo de lenguaje decide qué se aprendió.

## Qué trae

- **La semana**, de domingo a sábado: cuántos partidos tuvieron su cuenta y cuántos fueron inesperados, al lado de lo normal (8,2 de cada 100). El domingo no entra todavía: sus partidos no tienen la cuenta firme el lunes por la mañana.
- **Cinco conclusiones como mucho.** Cada una con su muestra, su escalón y lo que sigue. Primero lo que espera su sí, luego lo que contestó una prueba y lo que retiró la alarma esa semana, y después lo ya publicado. Lo que no cabe queda para el lunes siguiente.
- **Lo que está en camino**, en una línea: qué espera partidos nuevos, cuántas hipótesis hay en prueba, qué espera su sí.
- **La tabla que hay detrás**, en su consola: por tramo de probabilidad y por liga, cuánto decía la página y cuánto pasó en las últimas cuatro semanas, también donde cumple. Es lo que dice, para las unidades del eje 9, en qué tramos se puede confiar.
- **La lista de los inesperados de la semana**, en su consola: el marcador, qué pasó y cuánto le daba la página, el menos probable primero. Desde cada uno se abre su cuenta. Al lado, las ocho preguntas contadas entre esos partidos y entre los demás: un hecho que aparece igual en los dos lados no se toma por una causa.

Si nada pasa de lo que da el azar, lo dice y no concluye nada.

## Las preguntas son siempre las mismas

Quedaron escritas el 31 de diciembre, antes de la primera cuenta. De cada grupo se mira si pasó lo que la página decía:

| Grupo | Qué se compara |
|---|---|
| Por tramo | Cada cosa que la página dice (resultado, goles, ambos marcan, córners, tarjetas, goles antes del descanso), cuando daba 50 a 60 %, 60 a 70 %… |
| Por liga | Todo eso junto, liga por liga |
| La lectura | Cuando tenía dos hechos o más a favor de una idea, y cuando no: si la cifra de la página se quedaba corta o larga |
| El once | De los que daba como titulares, cuántos lo fueron |
| La crónica | De lo que anunció, cuánto pasó. Y aparte, según cómo se hizo: con la alineación oficial o antes de ella, con noticias del partido o sin ellas, y escrita por el modelo de lenguaje o por reglas (IA-695) |
| Los inesperados | Cuántos hubo, contra lo normal |

## La escalera

1. **Observación.** En las últimas cuatro semanas un grupo se aparta de lo dicho en tres puntos o más, con 50 partidos o más, y más de lo que da el azar después de descontar cuántos grupos se miraron.
2. **Se repite, o no se repitió.** Se mira **una sola vez más**, en los partidos que vinieron después, cuando ya son tantos como los que la mostraron. Si no vuelve a pasar, se cierra. Quien busca entre muchos datos siempre encuentra algo; lo que es casualidad no se repite.
3. **Hipótesis**, con su prueba escrita antes de mirar más datos. **Prueba** contra la referencia. **Prueba hacia adelante.** **Su sí.** **Publicado.** **Seguimiento.**

Cada conclusión se dice una vez por escalón; la que subió o bajó antes de contarse se dice solo como quedó. Además de las cuentas entran, con el escalón que tengan, los estudios terminados, lo que contestan las pruebas que corren solas y las correcciones que retira la alarma. Lo que contestó una prueba se dice con lo que averiguó, no con su nombre: «El modelo nuevo de tarjetas no acierta más que el que usa la página» (IA-707).

## La primera prueba que corre sola: los hechos de la lectura (IA-675)

Es el primer candidato de la escalera que usted aprobó. Un pick se apoya en hechos: «los dos marcaron en siete de sus últimos diez partidos». La cifra de la página ya conoce esos goles. La prueba pregunta, en todos los partidos con lectura y no solo en los que dieron pick: cuando ese hecho aparece, ¿pasa lo que señala **más veces de lo que la cifra ya decía**?

- Quedó escrita el 31 de diciembre, antes de que se jugara el primero de sus partidos (los del 1 de enero en adelante).
- Se mira dos veces y ninguna más: a los 3.000 partidos (en febrero, al ritmo de ahora) y a los 9.000. Lo hace solo el informe del lunes que los tenga.
- Contesta clase por clase: dice algo más, no añade nada, pasa menos de lo que decía la cifra, o todavía no se sabe.
- No cambia ningún pick. Si una clase no añade nada, le llega como propuesta: seguir contándola en la crónica y que deje de sumar para un pick. Eso lo decide usted.

## La segunda prueba que corre sola: «ambos marcan» (IA-682)

Entre el 26 de octubre y el 31 de diciembre, cuando la página daba 65 % o más a «ambos marcan» decía 68,4 y pasó 63,0 (584 partidos). La corrección que parecía arreglarlo no aguantó la prueba:

| Cuando la página daba 65 % o más | Partidos | Decía | Pasó |
|---|---:|---:|---:|
| Antes del 1 de diciembre | 393 | 68,7 | 62,1 |
| Desde el 1 de diciembre | 191 | 67,9 | 64,9 |

Ajustada cada semana solo con lo anterior, en 3.773 partidos no acertó más que la cifra de hoy. Por eso no se publicó. La misma pregunta se hace otra vez con partidos que nadie ha visto:

- Quedó escrita el 31 de diciembre, con los dos números de la corrección ya fijados. Cuentan los partidos del 1 de enero en adelante.
- Se mira dos veces y ninguna más: a los 2.000 partidos (hacia finales de enero) y, si no hay respuesta, a los 5.000. Lo hace solo el informe del lunes que los tenga.
- Contesta una de tres cosas: la página sigue exagerando y la corrección lo arregla (le llega como propuesta, y decide usted); sigue exagerando y esta corrección no lo arregla; o la cifra de hoy cumple y se queda.
- Mientras tanto nadie la ve y no cambia nada.

## Qué no hace

No cambia una probabilidad, un umbral ni un pick, y ninguna frase dice por qué pasó algo: hay una prueba que las revisa una por una. El informe queda guardado y no se reescribe.

## Mirarlo a mano

En el servidor, solo lectura: `python -m scripts.learning_report look` (qué diría ahora) o `look --at 2027-01-18T12:15:00Z`. Contrato para su consola: C-23, `GET /admin/intelligence/learning`. Para apagarlo: `predigolctl switch off FBI_LEARNING_REPORT`.
