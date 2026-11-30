# IA-234 · EXP-E4: modelo jerárquico de tarjetas frente al modelo actual (RP-9.4)

Qué es: el corredor del experimento EXP-E4 del plan de reestructuración de Intelligence y el **registro previo** de lo que el protocolo dejó para
el código. Pregunta: ¿compartir información entre ligas mejora, fuera de muestra, las tarjetas que hoy corren en sombra?

Qué no es: no cambia el modelo de tarjetas, ni ningún pronóstico, precio, pick o umbral. Nada lee su resultado para publicar. Un éxito **no
promueve nada**: habilita RP-3.3, que necesita su propia sombra prospectiva y la firma del dueño. Un abandono cierra RP-3.3 con evidencia.

**Estado a 29-nov-2026: escrito y probado con datos simulados; no se ha calculado ninguna puntuación de 2026.**

## Qué estaba aprobado y qué se registra aquí

El protocolo `proto-exp-e4-v1` (26-nov-2026, huella `ad471f26…d2c3`) no se toca. Dice la pregunta, la población (competiciones con 200 partidos
o más con estadísticas; 81 al registrarlo), el reparto del tiempo (ajustar con 2024-25, elegir con la segunda mitad de 2025, juzgar una vez con
2026 hasta la firma) y el criterio («mejora en la mayoría de competiciones, con la mejora mayor que su error»; abandono si «la mejora es menor
que el error»). El plan (RP-9.4) deja para el registro «hasta tres especificaciones preregistradas de nivel y dispersión por liga con
contracción».

Eso es el anexo **`exp-e4-def-v1`** (`fbi.families.exp_e4.definition()`), registrado el 29-nov-2026 con huella

    bf5dd1e5a837d8148b2dd0aa843b632dbd392cc9f26b037bc6cbdde1da047d3c

La huella se calcula sobre las constantes con las que corre el código (una constante que cambia, la cambia) y está fijada en
`tests/unit/test_exp_e4.py`. El corredor **se niega a calcular** si la definición del código no es la registrada o si el cálculo no es posterior
al día del registro. Otra definición es otra versión, con su fecha.

## El comparador: el modelo de hoy

`cards_lines_ft` tal como lo dice `fbi.families.forecast`, con sus constantes leídas de allí (nunca copiadas): cada liga ajustada sola con los
tres años de partidos ya conocidos (peso por antigüedad 0,0019 al día, contracción 32 de las fuerzas de los equipos), multiplicador de árbitro
(peso 150 tarjetas, con 5 partidos o más) y **una sola dispersión para todas las ligas**, medida fuera de muestra sobre los 120 días anteriores.
Donde esa medida tiene menos de 300 partidos el motor no dice nada, y ahí no se puntúa a ninguno de los dos. Una prueba comprueba, cifra a cifra,
que el comparador del experimento es lo que dice el motor (`forecast.out_of_sample`, el ajuste, el árbitro y la predicción).

## Las tres especificaciones (`hier-cards-v1`, `fbi.families.hier`)

| | Nivel de la liga | Dispersión de la liga |
|---|---|---|
| **S1** | el suyo, acercado al de su tipo de competición | como hoy: una para todas |
| **S2** | como hoy: solo el suyo | la suya, acercada a la de su tipo |
| **S3** | acercado al de su tipo | acercada a la de su tipo |

Equipo y árbitro son los mismos números en las tres. Cada una mide su dispersión sobre las cifras que ella misma dice.

**Cuánto se acerca** no es una constante elegida a mano: es la regla de un modelo jerárquico de dos niveles (contracción empírica, estimador de
DerSimonian y Laird). Con las ligas de un tipo se mide cuánto difieren **de verdad**, descontado el ruido de cada una, y cada liga pesa lo propio
como `diferencia real / (diferencia real + ruido propio)`. Si no difieren más que por ruido, todas toman el valor del tipo. Un tipo con menos de
tres ligas con estimación no forma grupo: sus ligas toman prestado del conjunto de todas.

- **Nivel:** logaritmo de la media de tarjetas por partido de la liga, con el mismo peso por antigüedad que el modelo. Sale un factor que
  multiplica las dos medias del partido, como el del árbitro.
- **Dispersión:** la misma medida de hoy, hecha para cada liga con sus predicciones fuera de muestra de la ventana. El valor del tipo es esa
  medida sobre todas las predicciones del tipo juntas, así que **si las ligas no difieren, cada una recibe exactamente la cifra de hoy**. Una liga
  con menos de 30 predicciones en la ventana toma la de su tipo.

## Tiempo, medida y veredicto

- Todo se calcula con lo conocido al empezar cada bloque de 28 días (un partido cuenta 6 horas después del saque).
- **Elegir:** de S1, S2 y S3, la de menor pérdida logarítmica media del total en los partidos del 1-jul al 31-dic-2025. En empate, S1 antes que
  S2 y S2 antes que S3 (la que menos cambia).
- **Juzgar, una vez:** partidos del 1-ene-2026 hasta la firma (26-nov-2026). En esa ventana solo se calcula la especificación elegida.
- **Medida:** por partido, pérdida logarítmica del **total de tarjetas** de la elegida menos la del modelo de hoy (menor que cero = mejora).
- **Población:** competiciones con 200 partidos o más con las tarjetas completas en los tres años anteriores a la firma. Una competición se
  **evalúa** con 30 predicciones o más en la ventana de juicio; con menos, sus partidos entran en la media pero no cuenta ni a favor ni en contra
  de la mayoría.

| Veredicto | Cuándo |
|---|---|
| Éxito | la diferencia media es menor que cero en **más de la mitad** de las competiciones evaluadas **y** el intervalo del 95 % de la diferencia media sobre todos los partidos (remuestreo de días enteros, semilla del protocolo) queda entero por debajo de cero |
| Abandono | ese intervalo no queda entero por debajo de cero: la mejora es menor que su error |
| Insuficiente | el intervalo queda por debajo de cero pero no mejora en más de la mitad; o hay menos de 41 competiciones evaluadas (la mayoría de las 81 registradas): no se declara nada |

Se informa y no decide: local y visitante por separado, las líneas 3,5, 4,5 y 5,5, las tres especificaciones en la ventana de elección, cuánto se
movió cada liga, Holm entre competiciones (cuáles mejoran por sí solas) y el signo en las dos mitades del periodo.

**La prueba se mira una vez.** Un veredicto que ya miró la ventana de juicio con esta definición se repite sin recalcular. La condición común de
los experimentos puede volver a lanzar un «insuficiente» cuando cambia el código de los modelos: en ese caso queda una fila que dice que repite
el veredicto anterior, y ningún partido se vuelve a leer.

## Cómo corre

Por el lanzador, fuera del trabajador (`python -m scripts.exp_run --due`, trabajo `experiments_due`: 1.536 MB y 1 hora de tope). Corre cuando
hay 41 competiciones o más que se pueden evaluar. Lee partidos terminados por `fbi.families.history` y escribe solo su veredicto. 0 solicitudes
al proveedor, 0 IA. **Al instalar el temporizador de los experimentos (IA-233, paso de Infraestructura o del dueño), EXP-E4 corre en la siguiente
pasada diaria.**

Coste medido **con datos simulados** del tamaño de producción (156.400 partidos, 85 ligas de 16 equipos, en la máquina de trabajo de 2
núcleos): 59 segundos y 216 MB. No está medido en el servidor.

## Límites que conviene saber

1. Donde más ayuda compartir información es donde falta muestra, y la población aprobada son las ligas con 200 partidos o más. En ellas el nivel
   propio ya es preciso: S1 apenas mueve nada (en las simulaciones, menos de un 1 %). El efecto, si lo hay, vendrá de la dispersión.
2. Es un método en dos etapas sobre el motor actual, no un ajuste conjunto. Si el veredicto es abandono, queda demostrado para estas tres
   especificaciones y no para toda idea jerárquica.
3. Las constantes del modelo de hoy (0,0019, 32 y 150) se eligieron en octubre con datos que incluyen parte de 2026: es un sesgo a favor del
   comparador, no del jerárquico.
4. El árbitro de un partido ya jugado se lee como quedó registrado; en producción solo se usa si estaba asignado antes. Afecta igual a los dos.
5. Si las competiciones que cumplen no son 81, el informe dice cuántas son y la mayoría es más de la mitad de las evaluadas.
6. Las ligas con menos de 200 partidos, que son las que más ganarían, no se prueban aquí: quedan para RP-3.3 si el experimento la habilita.

## Pruebas

- `tests/unit/test_families_hier.py` (17): con datos simulados de verdad conocida, el método recupera el valor de un grupo y cuánto difieren sus
  ligas; el valor contraído queda más cerca de la verdad que el propio y que el del grupo; cada tipo es su grupo; nivel con el peso por
  antigüedad del modelo; la información de la dispersión es la inversa de la varianza de su estimación; en ocho mundos de sesenta ligas la
  dispersión contraída acierta más que la propia y que la única; ligas que no difieren reciben la cifra de hoy.
- `tests/unit/test_exp_e4.py` (22): la huella registrada y el rechazo de otra definición o de un cálculo no posterior; el comparador es el motor
  de hoy cifra a cifra; nada se dice con un partido de su propio bloque o posterior; las mismas poblaciones para todos los modelos; la elección y
  el empate; los cuatro desenlaces del veredicto a mano; ligas simuladas cuya dispersión difiere dan éxito y ligas que no difieren dan abandono;
  en la ventana de juicio solo se calcula la elegida; sin competiciones suficientes no se mira la prueba.
- `tests/integration/test_exp_e4.py` (6): el recuento por competición coincide con lo que deja pasar la puerta de `history`; la población que
  cuenta el lanzador; sin historia no se mira ni se declara nada; el registro desde el guion del lanzador; una segunda corrida repite el
  veredicto sin leer ningún partido.
- Veintidós mutaciones del código, una a una (el ajuste conoce su propio bloque; lee toda la historia y no tres años; ventana de 90 días;
  árbitro ignorado; el motor no calla con menos de 300 partidos; mayoría con la mitad; abandono solo si empeora; sin mínimo para evaluar una
  competición; sin mínimo de competiciones; población contada sobre toda la historia; las tres especificaciones en la prueba; el empate prefiere
  la última; S1 sin medir su dispersión; nivel de hoy sobre predicciones de hace 120 días; S3 con la dispersión sin escalar; varianza leída en la
  cifra propia; valor del grupo como media; sin contracción; tipos ignorados en nivel y en dispersión; sin mínimo de predicciones; varianza del
  nivel sin muestra efectiva): las pruebas detectan las veintidós.
