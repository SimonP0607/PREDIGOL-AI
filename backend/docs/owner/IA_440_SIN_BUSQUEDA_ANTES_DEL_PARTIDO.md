# IA-440 · El informe de la mañana también cuenta los partidos que se quedaron sin la búsqueda de antes del partido

*Intelligence, 17-dic-2026. Sigue a IA-402 (`IA_402_EXA_TODOS_LOS_PARTIDOS.md`). Pedido del dueño del 16-dic: «que me avises en el telegram cuando se cortan y cuántos partidos faltaron y qué partidos eran», para saber cuánto presupuesto hace falta para cubrirlos todos.*

## Qué pasaba

Cada partido con cuota tiene dos búsquedas web: la de madrugada (`first`) y la de antes del partido (`pre`), cuando llegan las últimas noticias y las alineaciones. El informe de la mañana solo contaba los partidos que no tuvieron ninguna búsqueda en todo el día.

El 16-dic dijo: 49 partidos con cuota, 48 investigados, 1 sin investigar (un amistoso de nivel C). Era verdad, pero faltaba lo más grande: de esos 48, **23 se quedaron sin la búsqueda de antes del partido**, uno de ellos de nivel A, y el mensaje no lo decía.

De esos 23, 22 se cortaron por el presupuesto diario de Claude y 1 por el tope de partidos de la pasada:

- 14 por «presupuesto de la pasada»: la parte del día que le toca a la búsqueda de antes del partido ya estaba gastada.
- 8 por «cerca del límite»: con el día cerca de su techo, los partidos sin candidato a pick pierden primero la parte que se paga.

Ninguno se cortó por Exa: Exa gastó US$ 1,34 ese día y en diciembre lleva US$ 23,54 de 100. Ese día, la revisión de picks con el modelo se llevó US$ 3,32, la mayor parte de lo que gastó Claude.

## Qué hace

- El informe de la mañana (`exa-cuts-v2`) añade una línea de cuentas: «Con búsqueda antes del partido: N · sin ella por presupuesto o tope: M».
- Debajo de la primera lista añade una segunda: los partidos investigados de madrugada que se quedaron sin la búsqueda de antes del partido, por hora de inicio, con su nivel y el motivo. Un partido nunca sale en las dos listas.
- Cuando alguno de los motivos es del presupuesto de Claude, el mensaje lo dice en una línea: «cerca del límite», «presupuesto de la pasada» y «presupuesto agotado» son del presupuesto diario de Claude, no del de Exa.
- Entre las dos listas se nombran 40 partidos como mucho, y los demás se cuentan. Las cuentas y la nota van arriba: Telegram guarda los primeros 4.000 caracteres y, si un mensaje se pasa, solo se pierde el final de una lista.
- Solo lee, igual que antes: no cambia ningún presupuesto, ningún tope ni ninguna pasada.

## Despliegue

Sin interruptor ni migración. Sale con el primer informe de la mañana después del despliegue (00:20 de Bogotá).
