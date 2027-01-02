# IA-396 · Informe semanal privado de tus parlays

**Estado (15-dic): probado en local. Sin migración ni interruptor. Decisión del dueño del 15-dic-2026: «Informe automático de tus parlays: … esto sería solamente para mi usuario y para nadie más y hacer un análisis respecto a ellos para que también veas qué puede aprender».**

## Qué hace

- Cada lunes a las 13:05 UTC (08:05 en Bogotá), el worker (`owner_parlays_weekly`) lee los parlays de la cuenta del dueño y le manda un mensaje a su chat de Telegram: el mismo de sus avisos.
- La cuenta del dueño es la que dicen los ajustes del servidor (`FBI_OWNER_USER_ID`, su número), al lado del chat. Antes el worker la buscaba en la tabla de cuentas, que su usuario de la base no puede leer: por eso el informe del 21-dic-2026 no salió (SEG-040).
- **El mensaje cuenta:**
  - la semana anterior, de lunes a domingo en Bogotá, y todo lo anterior: hechos, ganados, perdidos, anulados y pendientes;
  - las unidades y el rendimiento por unidad apostada (una unidad por parlay, como se guarda; un parlay anulado devuelve su unidad y no cuenta como apostado);
  - los parlays por número de patas;
  - las patas por mercado y por cuota, cada grupo con lo que decían las casas (IA-728; antes, lo que decía su cuota, con el margen de la casa).
- **Lo que se ve**: desde el 2-ene-2027 (IA-728) se cuenta contra lo que decían las casas y solo se dice lo que pasa de lo que da el azar. Ver `IA_728_LO_QUE_ENSENAN_TUS_PARLAYS.md`.
- **Comprobado con los datos reales** (15-dic, solo lectura, sin enviar): el mensaje sale bien formado, con unos 1.500 caracteres; el límite de Telegram es 4.000.

## Lo que nunca hace

- Leer los parlays de otra cuenta.
- Dejar las cifras del dueño fuera de su mensaje:
  - ni en la base de datos (no pasa por `audit.notifications`);
  - ni en un documento ni en un registro: la fila de la ejecución solo cuenta cuántos parlays leyó, y la línea del registro solo dice que se envió.
- Predecir, recomendar apostar más o tocar un pick, un modelo o una probabilidad.

## Vuelta atrás

- Revertir el commit. No hay nada guardado que deshacer.
