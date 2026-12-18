# IA-419 · Una cifra de todos los partidos colgada del registro de un campo

*Intelligence, 16-dic-2026. Sale de la prueba A/B de la v4 del laboratorio del 16-dic, y se midió en las crónicas de lectores. Es una regla del código: vale para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

«Como visitante ha ganado dos de sus cinco partidos y ha perdido tres, **con 1,49 goles esperados a favor y 1,24 en contra por partido**», del Kawasaki Frontale.

- El 1,49 y el 1,24 son los goles esperados de sus últimos siete partidos con ese dato, **en los dos campos**.
- Colgados con «con» del registro como visitante, el lector los toma por los de esos cinco partidos fuera.

IA-415 ya no deja decir una cifra de todos los partidos como si fuera de un campo, pero solo leía la cifra con el campo justo detrás («1,36 goles esperados por partido en casa») o abriendo la frase («En casa, el Lecce genera 1,36…»). Esta forma, colgada del registro, se le escapaba.

## Qué hace

Se rechaza la frase cuando se cumplen las tres cosas:

- una cifra por partido que es una de las cifras citadas de todos los partidos (los goles esperados, o los goles de la forma);
- va colgada con «, con» ("with") de la frase del registro en un campo: un campo y una cuenta, sin marcadores, con el registro citado;
- no lleva una cuenta propia.

Con una cuenta propia se entiende que es de otros partidos, y la frase se queda:

- «…, con 1,63 goles esperados por partido en los últimos diez»;
- "…per match over ten matches";
- «…en siete partidos con estadísticas».

Tampoco se tocan:

- la cifra de la racha («en su racha reciente»);
- la que va detrás de unos resultados con su marcador («Ganó 3-0 al Portimonense en casa…, con…»).

## Medido (solo lectura, 14 días de crónicas guardadas, 2 a 16-dic)

- **Lectores:** de 4.200 frases candidatas, en 1.971 crónicas, se rechazan **18 en 13 crónicas**, todas de esta forma. Un ejemplo: «Ha ganado 5 de 6 partidos en casa, con 1,17 goles a favor y 1,0 en contra por partido en ese tramo», del New England, cuyos 1,17 y 1,0 son de su forma en los dos campos.
- **Con el repaso de hoy:** las 7 crónicas de esas 13 escritas desde el 12-dic se conservan sin la frase. Las 6 más viejas, del 4 al 9-dic, saldrían retiradas, pero 4 de ellas ya lo estarían con el código desplegado por las comprobaciones añadidas desde entonces. Todas son de partidos ya jugados: el repaso solo toca las crónicas a la vista.
- **v4:** ninguna en las 65 crónicas guardadas; una en la muestra A/B del laboratorio (Arminia Bielefeld: «…en sus últimos cuatro partidos fuera, con 1,1 goles esperados a favor y 1,08 en contra por partido»).

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo.

- Las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo, y la frase se quita con el rescate de IA-264.
- Para UX no cambia nada de forma.
