# IA-560 · Las familias dicen todas las líneas: goles por mitad, córners, tarjetas y amarillas

**Estado (25-dic-2026): hecho en código y probado en local. Sin interruptor ni migración. Ningún lector ve nada nuevo y ningún pick cambia.**

Sexto eje del dueño, paso 2 del orden que aprobó el 25-dic-2026. De su respuesta de ese día: «La idea aquí es calcular la probabilidad de todo»; «para cada partido analizar la probabilidad de esas líneas […] Todas las líneas»; «sin necesidad de una cuota, y que nosotros podamos establecer una cuota».

## Qué cambia

Las cuatro familias (goles por mitad, córners, tarjetas y amarillas) decían una escalera corta de líneas. Ahora dicen cada media línea que cotizan nuestras casas.

| Mercado | Líneas que decía | Líneas que dice ahora |
|---|---|---|
| Goles de la 1.ª mitad | 0,5 · 1,5 · 2,5 | de 0,5 a 4,5 |
| Goles de la 2.ª mitad | de 0,5 a 3,5 | de 0,5 a 4,5 |
| Goles de un equipo en la 1.ª mitad | 0,5 | de 0,5 a 3,5 |
| Goles de un equipo en la 2.ª mitad | 0,5 · 1,5 | de 0,5 a 3,5 |
| Córners del partido | de 8,5 a 12,5 | de 4,5 a 18,5 |
| Córners de un equipo | de 3,5 a 6,5 | de 1,5 a 10,5 |
| Tarjetas del partido | 3,5 · 4,5 · 5,5 | de 1,5 a 9,5 |
| Tarjetas de un equipo | 1,5 · 2,5 | de 0,5 a 4,5 |
| Amarillas del partido | 2,5 · 3,5 · 4,5 | de 1,5 a 8,5 |
| Amarillas de un equipo | 1,5 · 2,5 | de 0,5 a 4,5 |

- De 40 líneas a 98 por partido. Cada línea lleva su probabilidad y su cuota propia (1 entre la probabilidad), tenga o no precio en nuestras casas.
- De dónde salen las escaleras: medido el 25-dic-2026 sobre 14 días de precios y el Newcastle – Manchester City del 26-dic. Las tarjetas por equipo se cotizan de 1,5 a 3,5 y van una línea más a cada lado. Las amarillas no las cotiza ninguna casa nuestra: su escalera es la de PrediGol.
- No es un modelo nuevo. Cada familia ya calculaba la distribución entera del conteo; antes se guardaban unas pocas líneas de ella y ahora todas las que se cotizan.

## Líneas enteras y de cuarto

No se guardan. La ficha del partido (IA-559) las lee de las dos medias líneas vecinas cuando una casa las cotiza:

| Línea | Cómo se lee | Ejemplo: córners, la familia dice 64 % a más de 8,5 y 52 % a más de 9,5 |
|---|---|---|
| Entera (9) | Gana por encima de la media línea siguiente; devuelve lo apostado si cae justo en ella | «Más de 9»: gana 52 %, devuelve 12 %, cuota propia 1,69 |
| De cuarto (9,25) | Media apuesta en cada vecina | «Más de 9,25»: gana 52 %, devuelve 6 % |

Es aritmética exacta, pero la cifra no se ha medido contra resultados en esa misma línea: la ficha lo marca como riesgo. Va calibrada solo si sus vecinas lo están, y con el mayor de sus errores.

## Lo que gana la ficha

Calculado sobre las fichas reales del 25-dic; se comprueba con las fichas de después del despliegue.

| Partido del 26-dic | Selecciones con precio | Con cifra nuestra antes | Con cifra ahora | Siguen sin cifra |
|---|---|---|---|---|
| Newcastle – Manchester City | 482 | 236 (49 %) | 402 (83 %) | 80: hándicap por mitad 46, córners de la 1.ª mitad 18, tiros 12, par o impar por mitad 4 |
| Rotherham – Rochdale | 331 | 208 (63 %) | 281 (85 %) | 50: hándicap por mitad 40, córners de la 1.ª mitad 6, par o impar por mitad 4 |
| Aldershot Town – Woking | 404 | 187 (46 %) | 241 (60 %) | 163: córners 104, hándicap por mitad 43, córners de la 1.ª mitad 12, par o impar por mitad 4 |

- En el Newcastle – Manchester City no tenían cifra 246 selecciones con precio. La guía de IA-559 contaba 228: las 18 de córners de la 1.ª mitad iban aparte, en «no recomendar».
- En el Aldershot – Woking las casas cotizan córners, pero esa competición no trae córners en sus datos: sin datos no hay cifra. Queda como «disponible, sin datos suficientes».
- Lo que sigue sin cifra son los pasos 3 (31-dic: hándicap y par o impar por mitad, córners de la 1.ª mitad) y 4b (3-ene: tiros y faltas).

## Lo que no cambia, y por qué

Los que solo enseñan cifras las tienen todas. Los que deciden con ellas siguen leyendo la escalera de siempre.

| Quién lee las familias | Qué lee desde ahora | Por qué |
|---|---|---|
| Lo que ve un lector (Pronóstico, Mercados) | Lo mismo: solo las líneas firmadas | La lista de líneas firmadas es cerrada. Una prueba la mantiene dentro de la escalera de siempre |
| Apuestas simuladas de las familias | La escalera de siempre | Está a media medición (300 apuestas y valor de cierre no negativo). Con más líneas, «la mejor línea de cada mercado» sería otra y el criterio dejaría de ser el que se registró |
| Decisiones en sombra de las familias | La escalera de siempre | Es la misma regla |
| Paquete que leen los agentes (córners y tarjetas) | La escalera de siempre | Con todas las líneas sería casi tres veces más largo, en un agente que gasta presupuesto de lectores. Y la auditoría nocturna rehace cada paquete con las filas de su hora |
| Familia contra mercado, y las variantes | El total, sobre la escalera de siempre. Aparte, cada línea por separado | Para que el total siga diciendo lo mismo que ayer |
| Marcador de las familias | Las sumas, sobre la escalera de siempre. Aparte, las de todas las líneas | Una línea lejana es casi segura: contarla haría parecer mejores a todos los modelos de un día para otro, sin que ninguno haya cambiado |
| Calibradores de conteos | Su escalera prerregistrada | No leen estas escaleras |
| Vista previa de administración | Todas las líneas | Es donde se miran |

Una línea nueva entra en lo que lee una regla solo con su medición y con una decisión. Qué lee un pick es el eje 7.

## Cada línea se mide por separado

```
python -m scripts.families score --days 14 --lines
```

Por cada línea: lo que dijo el modelo, lo que decía el mercado, lo que pasó y quién quedó más cerca, con cuántos partidos y con su margen de error. Las líneas nuevas van marcadas con `*`.

- Hoy no hay ningún partido jugado con líneas nuevas guardadas: los primeros se califican desde el 27-dic.
- Hasta que una línea tenga su medición, la ficha la da como «sin calibrar» y «error sin medir»: lleva cuota propia y no lleva cuota mínima con valor.
- La primera lectura va en las muestras del eje: 30-dic (goles por mitad) y 2-ene (córners y tarjetas), junto con un recorrido hacia atrás sobre las temporadas guardadas.

## Coste (medido el 25-dic-2026 en producción, solo lectura)

| Qué | Hoy | Con este cambio |
|---|---|---|
| Filas de más/menos de las familias por partido y escritura | 80 | 196 |
| Filas que escriben las familias en un día normal | unas 3.500 (de 1.000 a 5.200 en los últimos ocho días) | unas 6.500 |
| Tamaño de la tabla de pronósticos | 644 MB, 1,28 millones de filas, en una base de 56 GB | unos 1,5 MB más al día |
| Primera pasada tras el despliegue | — | Se reescriben los juegos de todos los partidos por jugar, una vez: unas 55.000 filas |
| IA generativa | Ninguna | Ninguna: es cálculo |

## Versiones

Abre versión nueva de los cuatro modelos de familias, como IA-557: cualquier cambio en su código la abre. Es registro, en estado experimental; lo que ve un lector va por mercado, línea y firma, no por versión. No toca el código de los modelos de goles: la guardia del despliegue debe decir que no cambió.

## Lo que no hace

- No publica nada y no cambia ningún pick.
- No añade hándicap por mitad, par o impar por mitad ni córners por mitades: es el paso 3.
- No calibra las líneas nuevas: se miden primero. Sin medición no se llaman calibradas.
- No amplía la lista de líneas firmadas. Eso lleva su medición y su firma.
