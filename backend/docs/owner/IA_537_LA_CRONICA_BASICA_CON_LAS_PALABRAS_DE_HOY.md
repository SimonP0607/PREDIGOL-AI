# IA-537 · La crónica básica se vuelve a escribir cuando el código cambia sus palabras

**Estado (23-dic-2026): probado en local y medido en producción en solo lectura. Sin interruptor y sin migración.**

## Qué pasó

El 23-dic salieron dos despliegues seguidos. El primero (5:05 p. m.) llevaba una frase mal dicha: «parte de bajas de su proveedor de datos». La regla del dueño de ese mismo día es que ningún texto que lee un cliente dice de quién son los datos. El segundo (5:12 p. m.) la corregía.

Entre los dos corrió una pasada del trabajo de crónicas y escribió 134 crónicas con la frase vieja: 131 básicas y 3 del modelo. La crónica básica se escribía **una sola vez por partido** (por «historia» del partido) y no se volvía a mirar: corregir una frase en el código solo llegaba a las crónicas que se escribieran después.

| Qué | Resultado |
|---|---|
| Crónicas básicas escritas con la frase vieja | 131 |
| Crónicas del modelo escritas con la frase vieja | 3, corregidas solas en la pasada siguiente (5:18 p. m.) |
| Partidos que todavía mostraban la frase a las 5:40 p. m. | 89, todos con crónica básica (6 de las próximas 24 horas y 83 de uno a tres días) |
| … y a las 5:55 p. m. | 34 (en los demás había cambiado algo del partido) |
| Partidos afectados que empezaban antes de 6 horas | 0 |

Las crónicas del modelo se corrigieron solas: desde IA-340 se revisan todas otra vez cada vez que arranca el trabajador, y ahí el código vuelve a escribir sus frases. La básica no tenía esa revisión.

## Qué hace ahora

La pasada de la crónica básica hace lo mismo que ya se hacía con la del modelo:

1. Escribe lo que el código dice hoy de cada partido (no llama a ningún modelo y no cuesta nada).
2. Lo compara con la crónica guardada.
3. Si dicen otra cosa, guarda la de hoy. El lector ve la nueva.

Además:

- Si las comprobaciones de hoy ya no dejan en pie una crónica que se estaba mostrando, se retira (el lector se queda con los datos) y la cobertura deja de contarla.
- Si un partido no tenía crónica básica porque fue rechazada y hoy sí puede escribirse, se escribe.
- La fila anterior no se borra ni se cambia: la tabla solo añade. La nueva dice de cuál salió.
- La crónica reescrita conserva la hora de la que reemplaza: los hechos son los mismos.

## Cuándo ocurre

Lo que el código escribe solo cambia cuando arranca el trabajador: en un despliegue o al cambiar un interruptor. Por eso cada trabajador revisa cada crónica una vez, en su primera pasada, y después sigue como antes. No añade trabajo a las pasadas normales.

## Lo que se midió antes de fusionar

Ensayo en producción en solo lectura, con este código, a las 5:55 p. m. del 23-dic sobre los 163 partidos de los próximos tres días:

| Qué haría la pasada | Partidos |
|---|---|
| Reescribir la crónica | 34, los 34 por la frase del proveedor (una frase sale y una entra) |
| Dejarla como está | 33 |
| Escribir la primera (la historia cambió y aún no tenía crónica) | 96 |
| Retirar una crónica | 0 |
| Crónicas que cambiarían otra vez en la siguiente mirada | 0 |

Escribir de nuevo las 163 tarda unos 16 segundos, una vez por despliegue.

## Para qué más sirve

Cuando se encienda «mercados a mirar», el párrafo llegará a las crónicas que ya se están mostrando, no solo a las nuevas.

## Lo que no cubre

- Solo partidos por jugar (hasta tres días). La crónica de un partido ya empezado se queda como estaba.
- Los nombres de equipos corregidos llegan a la crónica básica en el siguiente despliegue o cuando cambie algo del partido, no al instante.
