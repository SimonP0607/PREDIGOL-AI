# IA-289 · Cupos leídos en su confederación (auditoría C-04)

*Auditoría correctiva, 5-dic-2026. Antes de proponer `FBI_CONTEXT_PLACES=on` se auditaron las plazas de stakes-v6 (en sombra) contra las tablas reales.*

## Lo que encontró la auditoría

Sobre 318 partidos con paquete (24 h atrás a 72 h adelante):

| Defecto | Dónde | Regla | Quién lo veía |
| --- | --- | --- | --- |
| «Gulf Club Champions League» leída como la Champions de la UEFA (`ucl`) | 7.º de Arabia, 3.º de Catar y los vecinos | v6 | Nadie (sombra) |
| «AFC Champions League 2» leída como la AFC Champions League | Arabia, Catar, EAU, Tailandia | v6 | Nadie (sombra) |
| «EL Qualification» leída como **ascenso** en una primera división | 3.º de la Ekstraklasa | v5 | **Lectores** |
| «League One (Promotion - Play Offs)», que para el 9.º es el play-off para **no bajar**, leída como ascenso | 9.º de la League One escocesa | v5 | **Lectores** |

## La corrección

- v6: los nombres se leen en la confederación de la competición (`fbi.competitions.confederation`). Fuera de la UEFA, «Champions League» es la de esa confederación (AFC, CAF, CONCACAF) y Europa o Conference League quedan como `continental`; una copa regional (Golfo, Árabe, ASEAN…) o la AFC Champions League 2 es `continental`, nunca la Champions.
- v5 (solo retira afirmaciones falsas, no añade ninguna): una «qualification» suelta es ascenso solo en una tabla que sube equipos; «X (Promotion - Play Offs)» sin la cabecera «Promotion - » es el play-off para conservar la plaza (descenso con play-off).

## Comprobación

Todas las tablas de liga con partido en las próximas 72 h (107 tablas, 1.716 equipos), leídas por producción y por esta rama: 67 cambios, todos de los tipos de arriba; 0 plazas fuera de su confederación, 0 ascensos en la mitad baja, 0 descensos en la mitad alta.

## Lo que no cambia

El criterio de UX-071 para los grupos de la segunda fase («Relegation Group»: se leen como pelea por no descender) y todo lo demás de v5. `FBI_CONTEXT_PLACES` sigue en sombra hasta una nueva auditoría tras el despliegue.

## IA-293 · Una plaza sin nombre es «continental»

Revisión a mano de 17 ligas principales (5-dic): la regla que llamaba Conference League a una plaza continental sin nombre en una tabla de la UEFA acertaba en la Bundesliga y la Serie A (6.º) pero no en la Ligue 1, cuyo 4.º («Qualifying») va a la previa de la Champions. Ahora solo se nombra la competición que nombra el proveedor; lo demás es «plaza internacional».
