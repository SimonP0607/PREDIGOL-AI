# IA-395 · Los reglamentos 2026 de la Primera B y de la Copa Colombia pasan a codificados

**Estado (15-dic): probado en local. Sin migración ni interruptor. Firma del dueño del 15-dic-2026: «Colombia B y Copa Colombia: FIRMO el cotejo de sus reglamentos».**

## Qué pasaba

- Los reglamentos 2026 del Torneo (Primera B, proveedor 240) y de la Copa (proveedor 241) estaban codificados en sombra desde el 20-nov (IA-149).
- Ningún lector los veía: `rules_for` respondía «reglamento no codificado» (`pending_review`) hasta que el dueño firmara su cotejo con el PDF oficial.

## Qué cambia

- Los dos ficheros pasan de `shadow` a `coded`, y `coverage.yaml` los cuenta como codificados.
- Desde el despliegue, `rules_for` los responde a todos: escenarios, perfiles y paquete de Intelligence.
- Solo la temporada 2026, la que cubren esos reglamentos. 2025 y 2027 siguen sin codificar.
- El acta firmada queda en el §5 de `IA_149_COTEJO_REGLAMENTOS_COPA_TORNEO_2026.md`.

## Qué no cambia

- La Primera A (DOC-008, arts. 27-34) sigue pendiente de la firma del dueño. Esta firma no la incluye.
- Las tablas colombianas siguen tras `FBI_COMPETITION_TABLES` (apagado).
- El esquema conserva el estado `shadow` para el próximo reglamento que se codifique antes de su cotejo.

## Después del despliegue

- `python -m scripts.ia_rules load` registra las dos versiones en `core.competition_rules`. Una tabla de solo añadir: no reescribe nada.

## Vuelta atrás

- Revertir el commit devuelve los dos ficheros a `shadow`. Las versiones registradas se quedan en la tabla y dejan de leerse.
