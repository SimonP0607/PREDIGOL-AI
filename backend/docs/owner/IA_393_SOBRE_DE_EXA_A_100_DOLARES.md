# IA-393 · El sobre de Exa sube a US$ 100 al mes

**Estado (15-dic): probado en local. Sin migración. Decisión del dueño del 15-dic-2026: «NUEVO PRESUPUESTO DE 100 DOLARES MENSUALES», «para que haya mejor búsqueda y llevar como llevamos de prioridad de ligas».**

## Qué pasaba

- El código nunca deja que un sobre pase de la cifra que decidió el dueño (`capability_budget.envelope_cap`). La decisión vigente era `envelopes-v2` (17-nov): producción 185, Exa 35, LAB 55.
- En el servidor, `FBI_AI_EXA_MONTHLY_BUDGET_USD` vale 50 desde el 3-dic (IA-265), pero el código aplicaba 35: el mínimo de las dos cifras.
- El 13-dic, el tope diario del sobre (dos veces la parte media del día de lo que queda del mes) cortó 42 búsquedas entre las 3:41 a. m. y las 3:13 p. m. de Bogotá.

## Qué cambia

- Nueva decisión `envelopes-v3` (15-dic, el dueño): **Exa 100**, producción 185 y LAB 55 sin cambios. El techo conjunto de 190 sigue sin aplicarse.
- Las decisiones anteriores se conservan tal cual: una decisión nueva es una versión nueva, nunca una edición.
- El panel sigue diciendo que el techo conjunto lo sustituyó `envelopes-v2` (la primera decisión que dejó de aplicarlo), aunque ya rija la v3.
- El código aplica la cifra del entorno sin pasar de 100. Al desplegar, el sobre efectivo pasa de 35 a 50 (lo que dice hoy el entorno). Sube a 100 cuando el kit cambie `FBI_AI_EXA_MONTHLY_BUDGET_USD` a 100 en una ventana anunciada.

## Qué no cambia

- El sobre sigue cortando cada búsqueda: al mes (100) y al día (dos veces la parte media de lo que queda). Exa nunca mueve el dinero de Claude, ni al revés.
- El precio con que el libro cuenta una búsqueda sigue en US$ 0,015. Exa publica US$ 0,007 por búsqueda `auto` con el texto de hasta 10 resultados. Mientras una factura o la página de uso de Exa no diga cuál es el bueno, el libro cuenta de más: el gasto real queda por debajo de lo que dice el panel, nunca por encima.
- Ningún texto, pick, probabilidad ni contrato cambia por esta pieza.

## Los topes diarios de partidos (decisión aparte, solo entorno)

- Fuera de las competiciones prioritarias del dueño (grupos 1 a 3 y la Primera A, que se buscan siempre), la primera pasada busca como mucho `FBI_AI_MAX_WEB_FIRST` partidos al día (20) y la previa `FBI_AI_MAX_WEB_PRE` (12). Con el orden de investigación encendido (14:09 UTC del 15-dic), van primero los del nivel B (ligas de nivel 1 y 2) y luego los del C.
- Medido en producción del 1 al 15-dic: los sábados hay unos 80 partidos del nivel B y se buscaron entre 11 y 14. Entre semana el tope casi no limita.
- Con 100 al mes caben más. La propuesta (kit, ventana anunciada) es 60 en la primera pasada y 24 en la previa. Estimación con el precio del libro: entre US$ 80 y 90 al mes; el tope diario del sobre impide pasar de 100.

## Vuelta atrás

- Del interruptor: el kit deja copia de `app.env` antes de cambiar y vuelve a 50 con la misma orden.
- Del código: revertir el commit deja `envelopes-v2` (Exa 35) como decisión vigente.
