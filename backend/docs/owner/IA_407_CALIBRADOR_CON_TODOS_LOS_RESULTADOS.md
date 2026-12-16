# IA-407 · Un calibrador ajustado con todos los resultados

*Intelligence, 16-dic-2026. Orden del dueño del 16-dic: «TODO DEBE ESTAR CALIBRADO … TAMBIÉN REALIZAR ESTA CALIBRACIÓN CON TODAS LAS FÓRMULAS … AL MENOS CON LOS PARTIDOS DE PRIMER NIVEL … Y CONTINUAR CON LAS DEMÁS HACIA ABAJO».*

## Por qué

Los calibradores de hoy (`cal-logit2-v1`) se ajustan con las selecciones que marcó la capa de decisión: los partidos y resultados en los que el modelo vio valor. Después se aplican a todos los resultados. AD-B10 (IA-406) mostró que así no sirven para las cifras sin precio. Los goles por mitad de `family-v1` (16 mercados que se evalúan aquí) no tienen ningún calibrador.

## La idea

Ajustar el calibrador con **todos** los resultados de **todos** los partidos terminados, por mercado y línea:

- **Cómo se ajusta.** En un mercado de sí o no, un platt (regresión logística sobre el logit de la cifra del modelo), con las mismas reglas que `cal-logit2-v1`. Con varios resultados, un platt por resultado frente al resto, y el mercado se escala para sumar uno.
- **Con qué datos.** Una ventana móvil de 28 días, con al menos 500 partidos en 3 días. Solo entran partidos que terminaron antes del día en que se lee la cifra. Nada de lo evaluado entra en su propio ajuste.

## Qué mide AD-B11 (`proto-ad-b11-v1`)

- **Rama A, cifras sin ningún precio.** 1X2, más/menos 2,5 y ambos marcan, con la misma unidad que AD-B10. Se entrena con la cifra de `forecast-v1` 48 horas antes del saque de los partidos anteriores.
- **Rama B, goles por mitad.** Resultado de cada mitad, mitad con más goles (del partido y de cada equipo), descanso/final, ambos marcan por mitad, más/menos por mitad y por equipo, y empate no válido por mitad. Se toma la cifra de `family-v1` 12 horas antes del saque, por mercado y línea. Las dobles oportunidades de mitad se derivan del resultado de su mitad y no se evalúan aparte.
- **Pasa si se cumplen las dos:** baja el log loss del modelo sin calibrar (el límite superior del intervalo, remuestreando días, es menor que 0) y cada resultado tiene un ECE de 0,03 o menos.
- **Muestra mínima:** 1.500 partidos en 5 días por mercado y línea.
- **El informe da también** el ECE del modelo sin calibrar, el desglose por momento, por modelo y por tramo de liga (grupos de prioridad 1 a 3 frente al resto), y cuántos ajustes diarios hubo.
- **Qué permite un PASA.** No enciende nada. Con un PASA puedes firmar que ese mercado y línea use `outcome-cal-v1`. Que el lector lo vea va después, con su interruptor apagado y el diseño de UX.

Córners y tarjetas siguen por su camino propio (AD-B07, calibrador de conteos): tres de sus cuatro familias ya están validadas y esperan tu firma.

## Resultado de la medición (16-dic, 03:15 UTC)

Una sola evaluación, hecha después de subir el protocolo (03:14 UTC). Se evaluaron partidos del 17-nov al 15-dic.

**Rama A, cifras sin ningún precio:**

| Mercado | Veredicto | Partidos (días) | Calibrada menos sin calibrar (IC 95 %) | ECE calibrada (sin calibrar) | Frente al precio del saque (informativo) |
|---|---|---|---|---|---|
| 1X2 | NO PASA | 2.764 (29) | +0,0025 (−0,0025; +0,0070) | 0,026 (0,019) | +0,029 |
| Más/menos 2,5 | **PASA** | 2.649 (29) | −0,0133 (−0,0190; −0,0075) | 0,011 (0,055) | +0,015 |
| Ambos marcan | **PASA** | 2.676 (29) | −0,0085 (−0,0143; −0,0035) | 0,008 (0,048) | +0,005 |

En 1X2 la cifra del modelo sin calibrar ya tiene un ECE de 0,019, y el calibrador no la mejora.

**Rama B, goles por mitad** (2.593 partidos en 30 días por mercado y línea; empate no válido, 1.560 y 1.699):

| Mercado | Veredicto | Calibrada menos sin calibrar (IC 95 %) | ECE calibrada (sin calibrar) |
|---|---|---|---|
| Mitad con más goles | **PASA** | −0,0030 (−0,0063; −0,0002) | 0,023 (0,039) |
| Mitad con más goles del visitante | **PASA** | −0,0049 (−0,0084; −0,0016) | 0,016 (0,024) |
| Mitad con más goles del local | NO PASA (por poco) | −0,0043 (−0,0089; +0,0001) | 0,009 (0,030) |
| Las otras 20 líneas | NO PASA | intervalos que incluyen el 0 o por encima | sin calibrar, entre 0,009 y 0,036 |

En la mayoría de los mercados por mitad que no pasan, la cifra del modelo sin calibrar ya tiene un ECE de 0,03 o menos. Por eso el calibrador no tiene nada que corregir. Que una cifra sin calibrar valga para el lector necesita su propio protocolo: se mide en partidos posteriores a su registro, porque estos ya se miraron.

## AD-B12: la cifra del modelo sin ajuste, medida en partidos nuevos (`proto-ad-b12-v1`)

Registrado en este mismo PR, antes de jugarse los partidos que juzga. Pregunta si, donde ningún calibrador mejora al modelo, la cifra del modelo sin calibrar vale por sí sola:

- **Pasa si se cumplen las dos:** cada resultado tiene un ECE de 0,03 o menos, y la cifra dice más que la frecuencia de cada resultado en los 28 días previos (el límite superior del intervalo es menor que 0).
- **Mismas unidades y mercados que AD-B11.**
- **Solo cuentan partidos con saque desde el 16-dic a las 05:00 UTC.** Los anteriores ya se miraron; se informan aparte, solo para comparar.
- **Muestra mínima:** 1.500 partidos en 5 días por mercado y línea. Hasta llegar, solo se cuenta cuántos lleva, sin mirar el resultado. Con unos 90 partidos al día, los mercados por mitad llegan hacia el 3-ene y el 1X2 sin precio un poco antes.

## AD-B13: ambos marcan con un precio de más de 6 horas (`proto-ad-b13-v1`)

También registrado en este PR, antes de los partidos que juzga. El sello estable no pasó en ambos marcan por poco (ECE 0,0302). AD-B13 prueba un logit2 (cifra del modelo y del mercado) ajustado con todos los resultados. Se aplica a la misma cifra que ve el lector en los días previos, con un precio de más de 6 horas:

- **Pasa si se cumplen las tres condiciones de la puerta de calibración:** baja el log loss del modelo, ECE de 0,03 o menos, y no queda más de 0,002 peor que el precio que usó.
- **Solo cuentan partidos desde el 16-dic a las 05:00 UTC.** Hasta 1.500 partidos en 5 días solo se cuenta, sin mirar. Llegada estimada: primeros días de enero.

## Orden de medición

`python -m scripts.ia_outcome_cal`: solo lectura; da el veredicto de AD-B11 por mercado y línea. Con `--identity`, el de AD-B12; con `--btts`, el de AD-B13.

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
