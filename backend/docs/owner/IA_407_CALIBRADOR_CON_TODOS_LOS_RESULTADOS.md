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

## Orden de medición

`python -m scripts.ia_outcome_cal`: solo lectura; da el veredicto por mercado y línea.

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
