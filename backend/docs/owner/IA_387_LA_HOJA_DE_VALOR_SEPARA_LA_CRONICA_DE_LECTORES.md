# IA-387 · La hoja de valor separa la crónica de lectores

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración. Solo informes de la consola.**

## Qué pasaba

La hoja de valor por proceso (RP-12.1, IA-378 e IA-383) tenía una sola línea de crónicas, «Crónicas de usuario», que mezclaba tres cosas:

- **Su coste** sumaba la crónica de lectores (`chronicles.chronicle`) y la crónica única v4 en sombra (`chronicle_v4`).
- **Sus unidades** eran solo las de la v4 (`ai.chronicles`). El 14-dic: US$ 9,94 frente a 1.557 crónicas v4, un coste por crónica que no era el de ninguna de las dos.
- Además, el informe de costes por capacidad (`capability-costs-v1`, el del panel de costes) daba a la crónica de lectores las pruebas del laboratorio con sus mismas instrucciones: del 7 al 14-dic, US$ 3,44 de pruebas (2.239 llamadas, pagadas con el sobre del laboratorio) junto a los US$ 4,51 de los lectores.

Es el criterio 11 del plan («falta separar en ella la crónica de lectores»).

## Qué hace ahora

- **Dos líneas** (`value-sheet-v2`):
  - **Crónica de lectores:** su coste fuera del laboratorio; sus unidades son las respuestas del modelo (una fila de `ai.user_narratives` con proveedor: aceptada, rechazada, inválida o fallida) y, útiles, las aceptadas. No cuentan el repaso de una crónica a la vista ni la que se conserva con una tabla nueva (`recheck`), ni la crónica básica, que escribe el código.
  - **Crónica única v4 (sombra):** su coste y las mismas unidades que tenía la línea anterior.
- **Las crónicas de lectores las lee un módulo aparte** (`fbi.ai.value_sheet_user_readers`), que solo importa el guion del dueño. Intelligence nunca lee la IA de los lectores (plan UX, A11); la prueba de aislamiento lo lista con su motivo, como el lector del libro de los lectores del panel de costes, y otra prueba comprueba que ningún módulo de `fbi` lo importa.
- **El informe de costes por capacidad** (`capability-costs-v2`) da al laboratorio (`rest.lab`, «Banco de pruebas») una llamada del laboratorio con las instrucciones de la crónica de lectores. Lo demás no cambia, y el total sigue cuadrando con el libro.

## Comprobado

- **Un fallo mío, visto en el CI y corregido:** la primera versión leía las crónicas de lectores desde el lector general de la hoja, que importa otro módulo de Intelligence, y la prueba de aislamiento (plan UX, A11) lo paró. Ahora lo lee el módulo aparte.
- **En local:** pruebas unitarias de las dos líneas, de la atribución del laboratorio y del aislamiento; pruebas de integración contra la base migrada (los lectores de la hoja, la crónica de lectores con filas de cada tipo y el panel de costes). `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura, con los archivos de la rama sobre el paquete desplegado:
  - **7 días:** crónica de lectores US$ 4,51 en 2.352 llamadas, 1.197 respuestas y 1.118 aceptadas (93,4 %): US$ 0,004 por crónica aceptada. Crónica v4 en sombra US$ 1,99, 1.545 válidas de 1.558. Laboratorio US$ 3,44. Total US$ 55,31, que concilia con el libro.
  - **30 días:** crónica de lectores US$ 16,67, 4.622 respuestas y 2.591 aceptadas (56,1 %; la aceptación de noviembre era mucho más baja que la de ahora). Laboratorio US$ 6,92. Total US$ 234,80, que concilia.

## Lo que no hace

- No cambia ningún sobre, tope ni interruptor: la hoja y el panel solo informan.
- No es el coste por partido con crónica antes del pitido: ese lo da la cobertura (`chronicle_coverage`, US$ 0,0061 el 13-dic), que cuenta partidos y no respuestas.
