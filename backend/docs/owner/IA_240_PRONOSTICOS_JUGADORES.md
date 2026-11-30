# IA-240 · Los pronósticos guardados de jugadores, frente a lo que ocurrió (RP-3.6, primer tramo)

Qué es: un informe de solo lectura que cruza cada pronóstico de jugador que el motor guardó antes del partido con lo que ese jugador hizo
después, y dice si lo que se dijo se parece a lo que ocurrió. Hasta ahora no existía: el plan lo anota como «siete estadísticas de jugador
pronosticadas sin evaluación» (hallazgo H10).

Qué no es: no da un veredicto («calibrado» o no), no pone umbral de calidad y no decide nada. Es una tabla para leerla tú, con su muestra en
cada celda. Los mercados de jugadores siguen apagados para cualquier lector. Tampoco es el estudio de faltas por partido y por liga: eso es
el segundo tramo de RP-3.6.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no
cambia nada: solo lee.

## Qué se juzga (declarado antes de leer un solo pronóstico)

La regla está escrita en el código antes de mirar ningún dato, para que no pueda moverse según lo que salga:

- Los pronósticos de la **última evaluación antes del partido** (entre veinte y diez minutos antes del saque).
- Solo de **titulares confirmados por la planilla oficial**, como pide la ficha. Si un jugador sale o no de titular es la otra mitad del
  motor y se mide aparte.
- De partidos **terminados**.
- De **una versión del motor cada vez**: la más nueva que haya en la ventana, salvo que pidas otra. Las demás se dicen con su recuento y no
  se mezclan.
- El resultado es la cuenta que da el proveedor, leída como la lee el propio motor: goles, asistencias, tiros, tiros a puerta, faltas
  cometidas, tarjetas (amarillas más rojas) y paradas.
- **Lo que no se puede contrastar no se inventa.** Un jugador sin fila de estadísticas en el partido, o con ese dato sin informar, no se
  juzga, y el informe dice cuántos son. Un dato sin informar nunca se toma por cero.

## Qué enseña

Para cada estadística, tres vistas:

1. **Todas sus líneas juntas.**
2. **Línea por línea** (más de 0,5, más de 1,5…).
3. **Por tramos de la probabilidad que se dijo** (de 0 a 10 %, de 10 a 20 %…): es la vista que dice si «un 70 %» ocurre siete de cada diez
   veces.

En cada celda: cuántos casos, lo que **se dijo** (la probabilidad media que dio el motor), lo que **ocurrió** (la parte de casos en que el
jugador superó la línea, con su intervalo al 95 %) y la diferencia en puntos. Positiva significa que el motor dijo más de lo que ocurrió.

**Las celdas con menos de 200 casos van marcadas «no leer»**, como pide la ficha. No se ocultan, para que se vea cuánto falta.

## El indicador del plan

«Estadísticas de jugador con calibración medida: de 0 a 7.» El informe lo da en su primera línea. Cuenta como medida la estadística que
tiene **al menos una línea con 200 casos o más**; no se suman líneas distintas para llegar al mínimo. Esa definición es mía: la ficha da el
mínimo de 200 por celda y el indicador, pero no dice cómo se unen. La dejo escrita aquí antes de la primera lectura.

## Cómo se lee

```
python -m scripts.ia_player_markets calibration --from 2026-11-01 --to 2026-12-01 [--engine player-engine-v2] [--json]
```

Abre la base en modo de solo lectura. `--from` y `--to` son días del saque (el segundo, sin incluir).

## Límites que conviene saber

1. Solo titulares confirmados y solo la última evaluación. Los pronósticos de la víspera y los de suplentes no están aquí.
2. La cobertura de estadísticas de jugador ronda el 70 % según el plan: los que faltan se cuentan como «sin fila», no como fallos.
3. Los casos de un mismo partido no son independientes entre sí (varios jugadores, varias líneas del mismo jugador). El intervalo que se
   muestra los trata como si lo fueran, así que es **más estrecho de lo que debería**: sirve para descartar, no para afirmar.
4. No compara con el precio de ninguna casa. El plan anota que hay una sola casa por línea; eso lo mide la otra orden de este mismo
   comando (`measure`).
5. No hay cifras de producción: cuántos pronósticos guardados de titulares hay hoy y qué celdas llegan a 200 se sabrá al correrlo.

## Pruebas

- `tests/unit/test_player_forecast_check.py` (20): lo que se juzga se llama como lo llaman la tabla y el motor, leído de su código (si el
  motor cambia cómo lee una tarjeta, la prueba falla); la celda y sus cuentas; el mínimo de 200; los tramos, en aritmética decimal; el
  cruce; el indicador; la versión más nueva por su número y no por su recuento; el informe y sus marcas; solo lee, no da veredicto y solo
  su comando lo importa.
- `tests/integration/test_player_forecast_check.py` (6), con base de datos real: cinco titulares con lo que hicieron; lo que queda fuera
  (la evaluación de la víspera, un titular estimado sin planilla, un suplente, el motor anterior, un partido sin terminar); una amarilla con
  la roja sin informar es una tarjeta y las dos sin informar es «sin dato»; otra versión solo si se nombra; los bordes de la ventana; el
  informe no cambia ni una fila.
- 28 mutaciones del código, una a una: las pruebas detectan las 28.
