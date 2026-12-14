# IA-383 · La hoja de valor concilia de verdad

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

La hoja de valor por proceso (RP-12.1, el informe de coste por unidad) compara su total con el libro de gasto y dice si concilia. Con IA-378 ya funcionaba, pero decía «concilia: False» casi siempre:

- 7 días a las 11:05 UTC: hoja US$ 55,00 frente a un libro de US$ 54,98.
- 30 días: tres céntimos de diferencia.

No faltaba ninguna fila. Eran dos cosas:

1. **Redondeo.** El informe de capacidades da cada capacidad en céntimos y la hoja sumaba esos céntimos. Siete líneas redondeadas se alejan del total exacto hasta medio céntimo cada una.
2. **Dos lecturas en momentos distintos.** Las filas por capacidad y el total del libro son dos consultas. Con el aislamiento por defecto, una llamada guardada entre las dos las hacía diferir unos céntimos. Por eso la hoja de 7 días a veces concilia y a veces no.

## Qué hace ahora

- La conciliación compara la suma exacta de las filas (`rows_usd`, la que ya da el informe de capacidades) con el libro. Las líneas siguen mostrándose en céntimos, y la hoja dice la suma sin redondear cuando no coincide con la de las líneas: «Total de la hoja US$ 55,22 (sin redondear US$ 55,21: cada línea va redondeada a céntimos) frente al libro US$ 55,21 · concilia: True».
- `scripts/ia_value_sheet.py` lee cada ventana en una sola foto de la base (`REPEATABLE READ`), así que las filas y el total del libro son del mismo momento.
- Una diferencia de verdad entre las filas y el libro se sigue diciendo: «concilia: False».

## Comprobado

- **En local:** prueba unitaria con siete líneas que suman 55,00 y un libro de 54,98 (concilia), una diferencia real (no concilia) y un informe sin `rows_usd` (como antes). `ruff` limpio.
- **Medido en producción,** en solo lectura, con el código de esta rama, tres veces seguidas: 7 y 30 días conciliados las tres (por ejemplo, 55,21 frente a 55,21 y 235,34 frente a 235,34).
