# IA-322 · Una crónica perdida por la forma de la respuesta se intenta una vez más (7-dic-2026)

**Qué pasaba.** La crónica de lectores no paga dos veces la misma entrada (los mismos datos del partido): si ya se aceptó o se rechazó, no se vuelve a pedir. Esa regla también se aplicaba a una respuesta **inválida**, la que vuelve con la forma mal: las noticias dentro de `es` y `en`, un campo de más… Una respuesta así no dice nada de los datos; es un fallo del proveedor. Aun así, el partido se quedaba sin crónica hasta que cambiaran los datos, cosa que a menudo no pasa antes del pitido.

**Medido (solo lectura, crónicas v3 de lectores de 7 días hasta el 7-dic a las 14:50 UTC).**

- Hubo 37 crónicas inválidas, de 1.066 intentos.
- 5 partidos se quedaron sin crónica antes del pitido con **solo** respuestas inválidas. 4 de ellos tras un único intento. Los 5 tenían todavía al menos 90 minutos hasta el pitido.
- Un ejemplo del 7-dic: Division 1 de Arabia Saudí, partido 7084289. Se intentó a las 06:02 UTC, con las noticias dentro de `es` y `en`; el pitido era a las 14:30 y no se volvió a intentar.

**Qué cambia.** Si la última respuesta a una entrada fue inválida y es la primera vez, esa entrada se vuelve a intentar **una vez** en el siguiente turno del partido. El turno llega como pronto dos horas después, y se aplican los mismos límites de siempre: 3 intentos al día por partido y el presupuesto de lectores. Si la segunda vuelve también inválida, la entrada queda contestada como hoy.

**Lo que no cambia.**

- Una crónica aceptada o rechazada por su contenido no se vuelve a pagar.
- La v4 en sombra sigue sin repetir nada.
- El coste: como mucho un intento más por respuesta inválida. Con 37 inválidas a la semana, menos de US$ 0,12 a la semana, dentro del techo diario de lectores.

**Con IA-314 (#795).** IA-314 ya repite la llamada dentro del mismo intento cuando la forma viene mal. IA-322 cubre lo que quede: un intento entero perdido por la forma.
