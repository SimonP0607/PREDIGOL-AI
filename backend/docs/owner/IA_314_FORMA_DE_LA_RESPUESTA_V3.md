# IA-314 · La crónica de lectores pide otra vez una respuesta con la forma mal (6-dic-2026)

**Qué pasaba.** La crónica v3 pide al modelo tres partes: el texto en español (`es`), el texto en inglés (`en`) y la traducción de las noticias (`news`). A veces el modelo devuelve otra forma: la lista de noticias dentro de `es` y de `en`, el español dentro de `en`, o `es` escrito como un texto en lugar de un objeto. El modelo de la respuesta la rechaza («Extra inputs are not permitted») y se pide otra vez, gastando la segunda oportunidad. Si la segunda vuelve igual, el partido se queda sin crónica.

**Medido en producción (solo lectura, 6-dic, 17:30 UTC).**

- En 48 h, 139 de las 840 llamadas de la crónica de lectores volvieron con la forma mal (17 %). El guardián de salidas, que está en sombra para esta superficie, las marca en el registro de lectores.
- En 24 h, 8 crónicas se perdieron por eso (`invalid_output`, dos llamadas pagadas cada una), y otras volvieron con el español vacío.

**Medido en el LAB (presupuesto de investigación, 50 partidos emparejados, `main` frente a la primera versión de la rama).**

| | Inválidas | Aceptadas | Llamadas | Llamadas con la forma mal | Coste |
| --- | --- | --- | --- | --- | --- |
| `main` | 2 | 45 (90 %) | 81 | 9 (11 %) | US$ 0,132 |
| Rama (instrucciones nuevas y reintento) | 0 | 47 (94 %) | 93 | 13 (14 %) | US$ 0,151 |

- Decirle la forma al final de las instrucciones **no bajó** el número de formas mal (14 % frente a 11 %). Solo cambió su tipo: más «`es` como texto» y menos «noticias dentro de `es`».
- Lo que salvó las crónicas fue el **reintento**. Por eso las instrucciones de la v3 se quedan como estaban.

**Qué cambia.**

- Si la respuesta vuelve con la forma mal, se pide **una** vez más diciéndole la forma que debe tener: tres claves arriba; `es` y `en` como objetos con solo los párrafos, nunca como texto; `news` con las traducciones, vacía si no hay nada que traducir.
- Esa llamada es una más: no gasta la segunda oportunidad del contenido. Es lo mismo que hace la v4 desde IA-292 e IA-298. El máximo sigue siendo tres llamadas por crónica.
- Las instrucciones de la v3 no cambian.

**Lo que no cambia.** Ninguna comprobación se relaja: una respuesta con la forma mal se sigue rechazando entera y nunca se le quita una clave para aceptarla. Tampoco cambian las instrucciones de la v3, los textos que pide, la v4 ni el presupuesto de lectores.

**Coste.** Una llamada más (unos 0,002 US$) solo en las crónicas cuya respuesta vuelve con la forma mal: un 15 % más de llamadas en la prueba (93 frente a 81), unos 0,10 US$ al día.
