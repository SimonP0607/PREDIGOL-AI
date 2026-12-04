# IA-278 · «Por qué estas dos» para el lector

*Segunda auditoría, C-02 y C-22. 4-dic-2026. Sigue a `FBI_PICK_WHY`.*

## Qué pasaba

IA-271 dejó las rutas de la consola (`/admin/intelligence/parlays/explanations` y `/parlays/{id}/explanation`), que son solo para el dueño. El lector no tenía ninguna ruta, y la web tenía el espacio reservado.

## Qué cambia

`GET /api/v1/parlays/{daily|multiday}/why` (`parlay-why-v1`, contrato `ParlayWhy`) responde por el parlay que la página muestra (las mismas patas y el mismo momento que `GET /parlays/{kind}`):

- `legs[]`: `{pick_id, fixture_id, market_key, selection, line, verdict, es, en}`. El porqué de cada pata es **la misma frase** que la tarjeta de su pick (`PickCard.why`), de una sola fuente.
- `legs_with_why`: cuántas patas tienen un porqué que se puede contar.
- `one_in`: todas ganan a la vez «1 de cada N» veces, según las probabilidades de PrediGol.
- `combination_es` / `combination_en`: la combinación en palabras. Dice que son partidos distintos tratados como independientes (su dependencia no se ha medido para el parlay), cuántas veces ganan todas a la vez y que un solo fallo pierde el parlay. Ningún precio sirve de razón y no se recomienda nada.

Acceso:

- `FBI_PICK_WHY=off`: 404.
- `shadow`: solo la vista previa del dueño (`?preview=shadow`); el lector recibe 404.
- `on`: los lectores.

## Para UX

Conectar el espacio reservado de «Por qué estas dos» a esta ruta, con el mismo parámetro `preview` que la página del parlay. Un 404 significa «todavía no se muestra».

## Vuelta atrás

`FBI_PICK_WHY=off` o revertir el commit.
