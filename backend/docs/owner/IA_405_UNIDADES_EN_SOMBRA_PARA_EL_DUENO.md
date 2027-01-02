# IA-405 · Las unidades en sombra, a tu vista (D8 sigue aplazada para lectores)

> **Desde IA-722 (1-ene-2027)** el informe cuenta los picks nacidos de la lectura de su partido, con la unidad de `stake-v2`: `IA_722_UNIDADES_Y_RIESGO.md`. Lo de abajo es como era hasta entonces.

*Intelligence, 16-dic-2026. Tu orden del 16-dic: «eso de los escalones fijos hay que hacerlo ya en sombra y ver cómo lo haces para yo poder verlo también».*

## Qué ya existía

La capa de decisión ya da a cada selección del día sus unidades en sombra (`intel.day_selections.stake_units`). La regla es `stake-v1` (`fbi.intel.stake`):

- un cuarto de Kelly sobre la probabilidad calibrada, redondeado hacia abajo a un cuarto de unidad;
- con el tope del estado de la decisión: cautela 0,25 u; aprobado y pick del día 1 u; premium 1,5 u;
- un parlay, como mucho 0,25 u.

Nadie las veía.

## Qué añade

Un informe solo para ti, por tu Telegram, los lunes a las 13:10 UTC (después del de tus parlays):

- la semana anterior y todo lo que va de las selecciones del día, picks y parlays por separado;
- con unidad fija (1 u por selección) y con las unidades en sombra: lo apostado, el resultado y el rendimiento;
- las selecciones que caen fuera de los escalones del contrato C-17 (0,25 / 0,5 / 0,75 / 1; un parlay, como mucho 0,5). Un premium a 1,5 u queda fuera;
- las que usaron un calibrador que no es campeón;
- un aviso de muestra pequeña por debajo de 100 selecciones liquidadas.

Para verlo en cualquier momento: `python -m scripts.ia_owner_stakes`.

## Lo que no cambia

- Ningún lector ve unidades y no se mueve dinero real. D8 sigue aplazada para lectores (§12 del Plan Maestro) hasta superar sus puertas.
- El informe solo lee (`intel.day_selections` e `intel.decision_outcomes`). Lo único que escribe es la fila de su ejecución, que cuenta las selecciones liquidadas.

## Despliegue

Sin migración ni interruptor. Desde UX-603 (30-dic-2026) no llega solo: se abre con el botón «Unidades de prueba» del mensaje del lunes.
