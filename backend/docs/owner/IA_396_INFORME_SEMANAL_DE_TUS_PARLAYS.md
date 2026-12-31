# IA-396 · Informe semanal privado de tus parlays

> **Desde UX-603 (30-dic-2026) no llega solo:** el mensaje del lunes trae tus parlays en dos líneas, y este informe se abre con su botón «Mis parlays, completo».

**Estado (15-dic): probado en local. Sin migración ni interruptor. Decisión del dueño del 15-dic-2026: «Informe automático de tus parlays: … esto sería solamente para mi usuario y para nadie más y hacer un análisis respecto a ellos para que también veas qué puede aprender».**

## Qué hace

- Cada lunes a las 13:05 UTC (08:05 en Bogotá), el worker (`owner_parlays_weekly`) lee los parlays de la cuenta del dueño y le manda un mensaje a su chat de Telegram: el mismo de sus avisos.
- La cuenta del dueño es la que dicen los ajustes del servidor (`FBI_OWNER_USER_ID`, su número), al lado del chat. Antes el worker la buscaba en la tabla de cuentas, que su usuario de la base no puede leer: por eso el informe del 21-dic-2026 no salió (SEG-040).
- **El mensaje cuenta:**
  - la semana anterior, de lunes a domingo en Bogotá, y todo lo anterior: hechos, ganados, perdidos, anulados y pendientes;
  - las unidades y el rendimiento por unidad apostada (una unidad por parlay, como se guarda; un parlay anulado devuelve su unidad y no cuenta como apostado);
  - los parlays por número de patas;
  - las patas por mercado y por cuota, cada grupo con lo que decía su cuota (1 / cuota, con el margen de la casa).
- **Lo que se ve** (`fbi.ops.owner_parlays.lessons`):
  - cuántos parlays perdidos cayeron por una sola pata;
  - los mercados y las cuotas en que las patas aciertan cinco puntos o más por encima o por debajo de lo que decía su cuota. Se mide contra la cuota, no con el acierto solo: un 54 % a cuota 1,60 no es lo mismo que a cuota 2,50;
  - el rendimiento de los parlays de hasta 2 patas frente a los de 3 o más. Con menos de 10 ganados en un lado, el mensaje avisa de que un solo parlay grande mueve mucho la cifra.
  - Cada cosa solo se dice con suficiente detrás: 20 patas por grupo, o 10 parlays por lado. Un grupo más pequeño se nombra como pequeño. Nunca se saca un patrón de unos pocos casos (regla 9 del §21 del plan).
- **Comprobado con los datos reales** (15-dic, solo lectura, sin enviar): el mensaje sale bien formado, con unos 1.500 caracteres; el límite de Telegram es 4.000.

## Lo que nunca hace

- Leer los parlays de otra cuenta.
- Dejar las cifras del dueño fuera de su mensaje:
  - ni en la base de datos (no pasa por `audit.notifications`);
  - ni en un documento ni en un registro: la fila de la ejecución solo cuenta cuántos parlays leyó, y la línea del registro solo dice que se envió.
- Predecir, recomendar apostar más o tocar un pick, un modelo o una probabilidad.

## Vuelta atrás

- Revertir el commit. No hay nada guardado que deshacer.
