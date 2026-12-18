# IA-366 · La lectura dice si hay crónica, si viene o si faltan datos

**Estado (13-dic): probado en local y medido en producción, en solo lectura. Se fusiona después de la ventana de `FBI_CONTEXT_PLACES`.**

## Qué pasa

El plan maestro pide que un partido sin los datos mínimos tenga un estado explícito de «información insuficiente», y que ese estado nunca se presente como una crónica. Hasta ahora ese partido llegaba con `narrative: null`, igual que uno cuya crónica aún no está escrita, y la web no podía distinguirlos.

Intelligence propuso el campo el 11-dic y UX lo aceptó en UX-321 (#834). La web ya lo pinta: con `insufficient` y sin crónica, muestra «Todavía no hay datos suficientes para contar este partido.».

## Qué hace ahora

`MatchReading.narrative_state` (aditivo, opcional):

- `written`: `narrative` trae la crónica.
- `pending`: el partido tiene historia que contar y su crónica no se muestra todavía. Puede que no esté escrita, que se esté escribiendo otra vez o que no pasara los controles. La web no dice nada nuevo.
- `insufficient`: el partido no tiene historia que contar, porque a un equipo le faltan sus últimos resultados (menos de dos). Por eso no se escribe ninguna crónica, ni la del modelo ni la básica.
- `null`: con la crónica de lectores apagada (`FBI_USER_NARRATIVE`), o si el partido aún no tiene paquete. Sin paquete no se sabe nada de sus datos.

`insufficient` usa la misma regla que el trabajo de crónicas cuando no escribe un partido (`story.Story.thin`). La lectura solo lee la historia otra vez en un partido sin crónica que mostrar.

## Comprobado

- Dos pruebas de integración en `tests/integration/test_user_narrative.py`:
  - `pending` antes de escribir la crónica, `written` después, nada con el interruptor apagado ni sin paquete.
  - `insufficient` en un partido con un equipo sin resultados, que el trabajo no escribe (`thin`).
- 288 pruebas unitarias y de integración de lectura, contratos, historia y crónicas. `ruff` y `mypy`, limpios.
- **Medido en producción el 13-dic a las 15:55 UTC**, en solo lectura y con el código de la rama. Partidos seguidos de los cinco días siguientes y los empezados hace menos de dos horas: 277.
  - 89 `written`, 147 `pending`, 40 sin paquete todavía (del 16 al 18-dic) y 1 `insufficient`.
  - El `insufficient` es Mineros Potosí – ABB (Primera División de Bolivia, 16-dic): PrediGol no tiene ningún resultado de Mineros Potosí.

## Riesgo y vuelta atrás

- Campo nuevo y opcional. La web ya lo lee, y solo cambia lo que ve el lector con `insufficient`.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.
