# IA-668 · El sello del partido

**Estado (31-dic-2026): escrito y probado con partidos de verdad en local. Falta publicarlo.** Lleva una migración (cinco tablas nuevas) y un interruptor que nace encendido, `FBI_MATCH_SEAL`. Es la primera pieza de su octavo eje: sin un antes que no se pueda tocar, el después no enseña nada.

## Qué es

En la última mirada antes del saque, a ocho minutos o menos, PrediGol guarda en una sola hoja **todo lo que la página del partido decía en ese momento**:

| Parte | Qué guarda |
|---|---|
| Las cifras | La probabilidad al lado de **cada** cuota, la de las casas, cuántas casas eran y la mejor cuota |
| Lo que se esperaba | Lo más probable de cada mercado, con goles, córners, tarjetas y goles antes del descanso |
| La crónica | Cuál estaba puesta, quién la escribió, a qué hora, con cuántos medios, y «Qué puede esperarse» palabra por palabra |
| Los picks | Cada pick dado y cómo estaba |
| Las bajas | Quién faltaba o estaba en duda, quién lo dijo, qué tan firme era y si la crónica lo contó |
| Las alineaciones | El once oficial, a qué hora llegó, y el once que PrediGol esperaba |
| Las versiones | Qué cuenta produjo cada cosa |

Desde que empieza el partido **la base de datos rechaza cualquier cambio**, con su propio reloj. No depende de que el programa se acuerde.

## Cómo se toma

Dos veces: una de reserva cincuenta minutos antes, por si el servidor se reinicia en mal momento, y la buena en los últimos ocho. Si una parte no se pudo leer, el sello lo dice y se vuelve a tomar dos minutos después, mientras haya tiempo.

No se calcula nada: cada parte se lee con la misma función con la que la lee la página. No pregunta al proveedor de datos ni a ningún modelo de lenguaje.

## Medido

Con 24 partidos de verdad, del 29 de diciembre al 1 de enero:

- Las cifras guardadas son **iguales** a las de la página, sin una diferencia.
- Hasta 849 líneas por partido. Ocupa unos 7 KB: un año entero cabe en menos de 1 GB.
- Un partido tarda menos de dos segundos en el servidor. El minuto con más partidos de los últimos 75 días tenía 131; la pasada empieza por el que juega antes y sigue dos minutos después con los que falten.

## Qué no hace

No cambia nada de lo que se ve, no mueve ninguna probabilidad y no toca los picks. Es el papel que se guarda en un sobre.

## Lo que sigue

- **La cuenta del partido** (10 de enero): lo que se esperaba y lo que pasó, línea por línea, contra este sello.
- Las demás tablas que crea la migración son para lo que sigue: la cuenta (IA-672), la hoja del club y el informe de los lunes.

## Mirarlo a mano

En el servidor, solo lectura: `python -m scripts.match_seal look --fixture <id>` y `coverage --days 7` (cuántos partidos con datos tienen su sello completo; la meta es 100 de cada 100).
