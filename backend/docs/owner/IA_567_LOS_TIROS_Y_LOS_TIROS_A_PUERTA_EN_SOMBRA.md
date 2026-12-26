# IA-567 · Los tiros y los tiros a puerta de cada partido, en sombra

**Estado (26-dic-2026): hecho en código y probado en local. Interruptor nuevo `FBI_FAMILY_OWN`, apagado por defecto: se enciende en sombra después del despliegue. Sin migración. Ningún lector ve nada nuevo y ningún pick cambia.**

Sexto eje del dueño. Su respuesta del 25-dic-2026 a la revisión del eje pide «calcular la probabilidad de todo», con cuota o sin ella, y de las líneas: «también lo mismo para córners, tiros, todos los mercados los cuales tienen que ver con un total». El orden que aprobó ese día («APRUEBO TODO») tiene los tiros, los tiros a puerta y las faltas con tope el 3-ene.

## Qué es

Ninguna familia decía nada de los tiros. Esto añade dos cuentas, del mismo tipo que las de córners y tarjetas (un ataque y una defensa por equipo y competición, y una dispersión medida en partidos que el modelo no había visto), fuera del código de las familias:

| Cuenta | Mercados que dice | Líneas |
|---|---|---|
| Tiros | Total del partido, de cada equipo y quién tira más | Total: 17,5 a 33,5 · cada equipo: 7,5 a 18,5 |
| Tiros a puerta | Total del partido, de cada equipo y quién tira más a puerta | Total: 4,5 a 13,5 · cada equipo: 1,5 a 7,5 |

Son todas las medias líneas de ese rango, con cuota en nuestras casas o sin ella: 85 selecciones de tiros y 51 de tiros a puerta por partido.

## Lo que se midió antes de construirla

Recorrido de 12 meses (18-dic-2025 a 25-dic-2026), semana a semana, cada semana solo con lo anterior a ella. 84.707 partidos leídos de 134 competiciones; 18.720 calificados en tiros y 18.781 en tiros a puerta, de 96 competiciones.

**El modelo sabe algo del partido.** Frente a decir siempre la media de la competición, acierta más: +0,097 de log score por partido en los tiros del local y +0,085 en los del visitante; +0,066 y +0,051 en los tiros a puerta.

**Pero se queda corto de nivel.** Esperaba 13,86 tiros del local y ocurrieron 14,26; 11,54 del visitante y ocurrieron 11,90: un 3 % de menos. Con eso, las líneas salen hasta 5,5 puntos fuera. Por eso estas dos cuentas nacen ya con el nivel reajustado cada semana (el mismo de IA-564: lo ocurrido entre lo dicho en los 28 días anteriores), y su dispersión se mide con ese nivel puesto.

Distancia entre lo dicho y lo ocurrido en las líneas de cada mercado, en puntos (media · peor línea):

| Mercado | Tal cual | Con el nivel de la semana |
|---|---|---|
| Tiros, total (17 líneas) | 3,98 · 5,55 | 0,81 · 1,50 |
| Tiros del local (12) | 2,51 · 3,44 | 0,46 · 0,90 |
| Tiros del visitante (12) | 2,43 · 3,27 | 0,21 · 0,55 |
| Tiros a puerta, total (10) | 2,18 · 3,39 | 0,86 · 1,67 |
| Tiros a puerta del local (7) | 1,70 · 2,40 | 0,55 · 1,05 |
| Tiros a puerta del visitante (7) | 1,16 · 1,91 | 0,38 · 0,85 |

El log loss mejora en los seis (tiros, total: 0,5104 → 0,5027; tiros a puerta, total: 0,4937 → 0,4916).

**Por tramos de probabilidad** la distancia es algo mayor: hasta 1,9 puntos en el total de tiros y hasta 3,2 en el de tiros a puerta. La cifra se pasa un poco de segura en los extremos: en «más de 27,5 tiros», cuando dice 16 % ocurre el 18 %, y cuando dice 74 % ocurre el 70 %. Eso lo corrige un calibrador, que estas cuentas todavía no tienen; por eso salen como «con datos» y no como «calibrada». La cuota mínima de la ficha descuenta la mayor de las dos distancias.

**Las faltas.** También se midieron (18.231 partidos): no necesitan nivel, sus líneas quedan a 1 punto como mucho. Pero el catálogo no tiene ningún mercado de faltas y ninguna de nuestras casas lo da: no se dicen hasta que haya dónde guardarlas y con qué liquidarlas.

**Por mitades.** Los tiros de cada mitad están en los datos desde 2024, pero el catálogo tampoco tiene mercado para ellos. Es el paso siguiente, con el mismo camino que los córners de cada mitad (IA-563).

## El nivel y la dispersión de esta semana

Medido el 26-dic-2026 en producción, solo lectura, con el código de este cambio (`python -m scripts.ia_family_own measure`). Semana del lunes 21-dic:

| Cuenta | Nivel: local · visitante | Partidos (28 días) | Dispersión: local · visitante · total | Partidos (120 días) |
|---|---|---|---|---|
| Tiros | × 1,0465 · × 1,0298 | 1.727 | 0,0566 · 0,0655 · 0,0153 | 7.373 |
| Tiros a puerta | × 1,0452 · × 1,0329 | 1.739 | 0,0353 · 0,0565 · 0,0168 | 7.414 |

Medir las dos cuentas llevó 7 minutos y medio en el servidor. Se hace una vez por semana; si la pasada llega tarde (las familias y su nivel tardaron más de 10 minutos), la semana se mide en la pasada siguiente, tres horas después, y hasta entonces no se dice nada nuevo.

**Un partido real**, Newcastle – Manchester City (26-dic), tal como lo diría la pasada:

| | PrediGol | La única casa que lo da (sin margen) |
|---|---|---|
| Tiros esperados | Newcastle 11,8 · City 14,9 | — |
| Más de 27,5 tiros | 43,2 % | 50,0 % |
| Más de 28,5 tiros | 37,0 % | 48,4 % |
| Quién tira más | Newcastle 30,3 % · los mismos 5,4 % · City 64,3 % | 30,3 % · 3,7 % · 66,0 % |
| Más de 9,5 tiros a puerta | 42,7 % | 50,0 % |

Una diferencia con una casa en un partido no dice nada por sí sola: es lo que el marcador semanal va a medir.

## Qué se guarda

| Qué | Dónde | Quién lo lee |
|---|---|---|
| Las probabilidades de cada mercado y línea | La tabla de pronósticos, con la versión `family-own-v1` | Solo la ficha del partido, que es del dueño |
| El nivel de cada semana: factores, partidos y ventana | Una versión por semana del modelo `family-shots_ft-level` y otra del `family-shots_on_target_ft-level` | La propia pasada, que lo lee en vez de medirlo otra vez |

- **Cuándo se escribe.** Con la regla de siempre: mercado nuevo, versión nueva o un resultado que se movió medio punto. Cada lunes cambia la versión, así que ese día se reescribe todo.
- **El nivel y la dispersión se miden una vez por semana**, en la primera pasada del lunes, y quedan en el registro de esa semana: las demás pasadas los leen. Salen de un mismo recorrido de las 22 semanas anteriores, reajustando el modelo cada lunes solo con lo que se conocía entonces. Es, tal cual, la variante que se calificó en los 12 meses de arriba.
- **No toca el código de las familias**, así que no les abre versión nueva.
- **No existe un modelo `family-shots_ft` sin nivel**: nunca se dice tal cual, así que no se guarda.

## Un hallazgo sobre la dispersión

Las cuatro familias miden su dispersión con un solo ajuste hecho 120 días atrás: comparan lo que ese ajuste viejo decía con lo que pasó después. En los tiros, medida así sale entre un 15 % (cada equipo) y un 30 % (el total) más grande que con los reajustes semanales, y las líneas alejadas del centro quedan alrededor de 1 punto fuera (medido el 26-dic-2026 con la historia exportada: 84.707 partidos).

| | Local | Visitante | Total |
|---|---|---|---|
| Con un ajuste de hace 120 días (como las familias) | 0,0666 | 0,0745 | 0,0206 |
| Con reajustes semanales (como se calificó) | 0,0580 | 0,0664 | 0,0158 |

Por eso los tiros no usan la forma de las familias. Falta medir cuánto pesa esto en córners, tarjetas y goles por mitad: es del paso de la incertidumbre medida (tope 4-ene), y no se toca nada de las familias sin esa medición.

## En la ficha del partido

La ficha (`python -m scripts.ia_market_sheet show --fixture ID`) enseña ahora estas líneas, con cuota o sin ella:

- **Clase «con datos»**, nunca más arriba: nadie ha firmado estas cifras, así que no están selladas, y de ahí no sale un pick.
- **Cuota propia** (1 / probabilidad) en todas. **Cuota mínima con valor**, solo donde se le pasa el error medido de la línea (el de la tabla de arriba, línea por línea).
- **Estado del mercado**: el del catálogo, sin tocarlo. Hoy los tiros los da una sola casa («menos de 3 casas») y los de cada equipo, ninguna («sin cuotas»).

## Lo que cambia fuera de la ficha, y lo que no

| Dónde | Qué pasa |
|---|---|
| Páginas, crónicas, picks, parlays, decisiones | Nada. Ninguno pide la versión `family-own-v1` |
| Vista previa del administrador | Nada. Sigue enseñando las familias y ninguna cifra de tiros |
| Consola de disponibilidad del administrador | Un mercado de tiros pasa a decir «probabilidad calculada: sí · autorizada: no». Es cierto, y solo lo ve el administrador |
| Medición semanal del catálogo | Cuenta partidos con modelo en los mercados de tiros. No cambia su estado: con una casa sigue en «menos de 3 casas», y para ser evaluable hacen falta tres y un calibrador validado |

## El marcador

`python -m scripts.ia_family_own score --days 14`

Por cuenta, mercado y línea: partidos, lo dicho, lo ocurrido y la distancia en puntos, con la última fila guardada antes de empezar cada partido. Una línea con menos de 50 partidos se enseña, pero no se lee.

No hay mercado contra el que medir: una sola casa da algunas líneas. Lo que este marcador dice es si la cifra está bien calibrada, no si le gana a nadie.

## Órdenes

| Para | Orden |
|---|---|
| Ver el nivel con que se dijo cada semana | `python -m scripts.ia_family_own levels` |
| Medir ahora el nivel y la dispersión de la semana (no guarda nada; tarda unos minutos) | `python -m scripts.ia_family_own measure` |
| Ver lo que se diría de un partido (no guarda nada) | `python -m scripts.ia_family_own measure --fixture ID` |
| Leer el marcador | `python -m scripts.ia_family_own score --days 14` |
| Encender la sombra | `predigolctl switch set FBI_FAMILY_OWN=shadow --why "…"` |
| Apagarla | `predigolctl switch off FBI_FAMILY_OWN --why "…"` |

Encendida, la pasada corre después de la de las familias y la del nivel (cada 3 horas), con el mismo instante. Apagada, no corre nada. Las órdenes de lectura abren la base en solo lectura.

## Qué falta

- Leer el marcador con una semana guardada y traer la muestra (tope 3-ene).
- Los tiros de cada mitad y las faltas: necesitan primero su mercado en el catálogo y su regla de liquidación.
- Qué hace un pick con una cifra «con datos» y sin cuota en nuestras casas es del séptimo eje.

## Dónde está

- `backend/src/fbi/familylevel/own.py`: las dos cuentas, el interruptor, la pasada y el marcador.
- `backend/src/fbi/familylevel/job.py` y `level.py`: el nivel de la semana y su registro (IA-564).
- `backend/scripts/ia_family_own.py`: las órdenes del dueño.
- `backend/src/fbi/api/services/market_sheet.py`: la ficha lee la versión.
- `backend/apps/worker/scheduler.py`: la pasada, después de la del nivel.
- `backend/deploy/vps/switches.conf`: el interruptor, con su decisión.
- Pruebas: `backend/tests/unit/test_family_own_ia567.py` y `backend/tests/integration/test_family_own_ia567.py`.
