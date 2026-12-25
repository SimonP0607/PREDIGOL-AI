# IA-559 · La ficha de un partido: cada mercado, línea y selección con su cifra, su cuota propia y su clase

**Estado (25-dic-2026): construida, probada en local y leída sobre cuatro partidos reales del 26-dic. Sin interruptor ni migración. Es privada y de solo lectura: ningún lector la ve y no cambia ningún pick.**

Sexto eje del dueño: «Analizar todos los mercados y líneas posibles». Es el paso 1b del orden que aprobó el 25-dic-2026: los siete datos de su punto 9.3 en un solo sitio, las seis clases de su punto 9.4 por partido, mercado y línea, y lo que añadió en su respuesta: «calcular la probabilidad de todo», con cuota o sin ella, y la cuota que pondríamos nosotros.

## Qué es

Una fila por cada selección de cada línea de cada mercado de un partido, tenga o no precio en nuestras casas.

| Lo que pidió (9.3) | Lo que lleva la fila |
|---|---|
| Probabilidad de PrediGol | La cifra calibrada donde hay un calibrador validado o una línea firmada. Donde no, la del modelo, marcada como sin calibrar |
| Probabilidad implícita en la cuota | 1 entre la mejor cuota de nuestras casas, y cuántas casas la cotizan |
| Probabilidad de mercado sin margen | El consenso de las casas, quitado el margen por el método de Shin |
| Incertidumbre | El error medido de ese tipo de cifra contra partidos ya jugados. Donde nadie lo ha medido, la fila lo dice |
| Calidad y cobertura de datos | La clase de datos de la competición. Si no son aptos, el partido no lleva cifra |
| Estado de calibración | Calibrada o sin calibrar y por qué, y el estado del mercado en el catálogo |
| Riesgos del mercado | Puede devolver, línea de cuarto, pocas casas, precio viejo o atípico, regla distinta entre casas, cifra por encima del mercado |
| Cuota propia | 1 entre nuestra probabilidad: la cuota que pondríamos nosotros |
| Cuota mínima con valor | La cuota desde la que habría valor, sobre la cifra prudente |

## La cifra prudente

La cuota mínima no sale de nuestra cifra tal cual. Sale de la cifra prudente: nuestra probabilidad, bajada a la del mercado cuando la supera, menos nuestro error medido.

Por qué. Medido en producción el 25-dic-2026: los 11 calibradores en vigor de los cinco mercados principales pesan el mercado entre 1,10 y 1,33 y nuestro modelo entre −0,15 y −0,27. La cifra calibrada es la del mercado, empujada en contra de lo que dice el modelo. Ninguno le gana al mercado: diez quedan igual o un poco peor y uno 0,0003 mejor.

| Mercado y modelo | Nuestra cifra calibrada | El mercado solo |
|---|---|---|
| Resultado (elo) | 0,5844 | 0,5838 |
| Goles (poisson) | 0,6267 | 0,6259 |
| Hándicap asiático (poisson) | 0,6145 | 0,6135 |
| Ambos marcan (poisson) | 0,6816 | 0,6813 |
| Doble oportunidad (poisson) | 0,6428 | 0,6422 |

(Pérdida logarítmica en el recorrido hacia delante de cada calibrador; menos es mejor.)

Ejemplo del 26-dic, Rotherham – Rochdale, gana el local: el modelo dice 33,7 %, las casas 49,4 % y la cifra calibrada 53,1 %. Esos 3,7 puntos por encima del mercado no son valor: son el sitio donde el modelo más discrepa de las casas. Es lo que usted escribió en 9.3: una diferencia frente a la cuota no demuestra valor por sí sola.

Donde nuestras casas no cotizan una selección no hay consenso en el que apoyarse: la cifra prudente es la nuestra menos su error.

## Las seis clases (9.4)

| Clase | Qué significa en la ficha |
|---|---|
| 1 · Disponible | Al menos una de nuestras casas la cotiza ahora |
| 2 · Con datos suficientes | Tenemos cifra, el mercado tiene regla de liquidación y los datos de la competición son aptos |
| 3 · Calibrada | Esa cifra está calibrada o firmada |
| 4 · Merece investigación | Calibrada, con 3 casas o más, y la mejor cuota llega a la cuota mínima sin ser un precio atípico |
| 5 · Elegible | Calibrada, en un mercado evaluable del catálogo, con 3 casas o más y precio de menos de 3 horas |
| 6 · No recomendar | El mercado no se puede evaluar (sin regla de liquidación, fuera de alcance) o los datos de la competición no son aptos |

- Una fila se lista en la 6; si no, en la 5; si no, en la 4; si no, en la última de 1, 2 y 3 que pasa. Y dice por qué no está en las otras.
- «Elegible» quiere decir que puede considerarse para pick. Cuál se elige y con qué argumento es el eje 7.
- «Merece investigación» hoy solo mira el precio. Las razones que vengan de las noticias son el paso 7 del eje (7-ene).
- Que nuestras casas no coticen un mercado no lo manda a la clase 6. Las amarillas tienen regla, modelo y líneas firmadas, y ninguna casa nuestra las cotiza: salen como «calibrada, sin precio en nuestras casas», con su cuota propia y su cuota mínima.
- Los umbrales no son nuevos: 3 casas es la decisión n.º 7; las 3 horas son las de la capa de decisión; el precio atípico es el de Mi parlay. Una prueba los mantiene iguales.

## De dónde sale cada cifra

No calcula nada que otro módulo no calcule ya. Lo pone junto.

| Qué | De dónde |
|---|---|
| Precios | Los de la pestaña Mercados: un precio por casa |
| Mercado sin margen | Método de Shin por casa y media de las casas, como en los cinco mercados principales |
| Goles del partido entero (resultado, doble oportunidad, empate no apuesta, total, por equipo, hándicap) | La cifra única (`forecast-v2`), pedida para toda la escalera: goles de 0,5 a 7,5, hándicap de −4,5 a +4,5 y cada línea que cotiza una casa |
| Mitades, córners, tarjetas y amarillas | Los pronósticos guardados de las familias, con el calibrador o la línea que usted firmó donde los hay |
| Estado del mercado | El catálogo de estados (decisión n.º 7), leído y nunca editado |
| Error de una cifra calibrada de los cinco principales | El error del recorrido hacia delante de su propio calibrador |
| Cualquier otro error | Lo trae quien pide la ficha, medido. La ficha no se inventa ninguno: sin error medido no hay cuota mínima |

## Tres cosas medidas para poder hacerla (25-dic-2026, solo lectura)

**1. Cualquier línea de goles sale de las siete cifras guardadas del modelo.** El modelo de goles solo guardaba las líneas que las casas tenían abiertas cuando calculó: 112 de los 136 partidos del 26-dic no tenían cifra en hándicap, doble oportunidad ni goles distintos de 2,5 (49 de 442 en los siete días anteriores). La ficha rehace la matriz de marcadores del modelo a partir de sus siete cifras guardadas y saca de ella cualquier línea, sin tocar el modelo. Comprobado sobre 135.738 líneas guardadas de 18 días: la línea rehecha y la guardada difieren como mucho en 0,00013 puntos, y ningún partido falló.

**2. El margen se quitaba de dos maneras.** Los calibradores usan el método de Shin; la pestaña Mercados reparte el margen en proporción. Lo dicho frente a lo ocurrido, 30 días, último consenso antes del partido, 3 casas o más:

| Tramo | Reparto proporcional | Shin |
|---|---|---|
| Goles, menos del 10 % | Dijo 7,6 %, ocurrió 4,4 % | Dijo 6,3 %, ocurrió 6,0 % |
| Goles, del 10 al 25 % | Dijo 17,0 %, ocurrió 15,1 % | Dijo 17,2 %, ocurrió 18,1 % |
| Resultado, menos del 10 % | Dijo 7,0 %, ocurrió 5,5 % | Dijo 6,4 %, ocurrió 5,8 % |

La ficha usa Shin. La pestaña Mercados sigue como estaba; cambiarla es una propuesta aparte, con su medición.

**3. El error de las cifras sin calibrador propio** (30 días; distancia entre lo dicho y lo ocurrido en cada línea, más el error de muestreo):

| Tipo de cifra | Error (puntos) |
|---|---|
| Familias firmadas | de 1,0 a 3,7 (incluye partidos con los que se ajustó el calibrador) |
| Familias sin calibrar | de 1,0 a 6,2 |
| Modelo de goles sin calibrar, por línea | goles de 0,5 a 6,9; hándicap de 1,5 a 6,0 |
| Calibradas de los cinco principales | resultado 0,9; hándicap 0,7; goles 0,6; ambos marcan 0,5 |

Es provisional: la medición definitiva, por mercado, línea y nivel de liga, es el paso 5 del eje.

## Lo que se vio en cuatro partidos del 26-dic (leídos el 25-dic a las 5:06 p. m. de Colombia)

| Partido | Selecciones | 1 Disponibles | 2 Con datos | 3 Calibradas | 4 Investigar | 5 Elegibles | 6 No recomendar |
|---|---|---|---|---|---|---|---|
| Newcastle – Manchester City | 536 | 482 | 272 | 147 | 0 | 73 | 36 |
| Rotherham – Rochdale | 409 | 331 | 268 | 137 | 0 | 59 | 24 |
| Aldershot Town – Woking | 439 | 404 | 204 | 98 | 2 | 65 | 30 |
| Al-Khor – Al-Rayyan (datos no aptos) | 270 | 270 | 0 | 0 | 0 | 0 | 270 |

Las clases 1 a 5 se cuentan por pertenencia. En el Newcastle – Manchester City, 228 de las 482 selecciones con precio no tienen todavía cifra nuestra: córners fuera de 8,5 a 12,5, hándicap por mitad, líneas enteras y de cuarto de las mitades, tarjetas fuera de 3,5 a 5,5, tiros. Son los pasos 2 a 4 del eje.

## Cómo se pide

```
python -m scripts.ia_market_sheet show --fixture 7890
python -m scripts.ia_market_sheet show --fixture 7890 --errors errores.json --json
```

Solo lee. `--errors` trae los errores medidos de las cifras sin calibrador propio.

## Lo que no hace

- No publica nada. Lo que ve un lector sigue con sus reglas: solo cifras calibradas y líneas firmadas.
- No cambia qué lee un pick. Eso es el eje 7.
- No toca el código de los modelos: una línea de más en esos paquetes abre versión nueva de todos los modelos.
- No edita el catálogo de estados. El que lee el producto es del 17-nov-2026; medido hoy, la doble oportunidad ya pasaría a evaluable. Refrescarlo es el paso 5b, con su sí.
