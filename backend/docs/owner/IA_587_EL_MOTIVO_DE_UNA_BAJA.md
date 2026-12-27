# IA-587 · El motivo de una baja que llega sin motivo

**Estado (27-dic-2026): construido. Sin migración ni interruptor. Sale con las noticias del partido (`FBI_NEWS_USERS`).**

Quinto eje del dueño, repaso del 26-dic-2026: «que falta que no se te salte nada».

## Qué pasaba

«Inactivo» es el motivo que más se repite en el parte de bajas: 122 de unas 700 en diez días, una de cada seis. No dice nada, así que la página enseñaba «Inactivo» y la crónica, solo que no juega.

De esos 122 jugadores, 58 los daba por lesionados o sancionados una página que PrediGol ya había leído para ese mismo partido.

## Qué hace

Lee el motivo en las frases que ya guardamos de esas páginas. No busca nada nuevo ni pregunta a ningún modelo.

| Regla | Detalle |
|---|---|
| De quién | Solo del mismo jugador, identificado contra las plantillas |
| Qué cuenta | Noticias confirmadas o probables que lo dan fuera o en duda. Un rumor, no |
| Varios medios | Cada medio, un voto. Gana el motivo más concreto y más repetido |
| Si no coinciden | Rodilla en uno y tobillo en otro: «Lesión», sin más. Lesión en uno y sanción en otro: nada |
| Si nadie lo dice | Se queda como estaba |

Probado con esos 122: 45 reciben motivo; 15, uno concreto (rodilla, gemelo, isquiotibiales, enfermedad, sanción…). En la crónica entrarían 19, los que son seguros.

## Dónde se ve

| Sitio | Qué cambia |
|---|---|
| Página del partido, bajas | El dato llega con el nombre del medio y su enlace, al lado del parte y sin sustituirlo. Falta que UX lo pinte |
| Crónica | Dice el motivo como en cualquier baja, solo si la noticia es confirmada o lo cuentan dos medios |

Ningún pick, ninguna probabilidad y ningún modelo lee este dato.

## Para UX

En `GET /api/v1/matches/{id}/center`, cada baja puede traer `cause`: `{ reason, source_name, source_url }`. Solo llega cuando `reason` no dice nada. `cause.reason` usa el mismo vocabulario que `reason`, así que `injuryLabel(cause.reason)` ya lo pone en palabras. Falta si nadie lo contó.

## Dónde está

`src/fbi/ai/absence_cause.py` (la lectura, sin base de datos salvo una consulta), bloque `absence_causes` del paquete (solo lo lee el código), `api/services/center.py`, `api/services/story.py::absence_facts`. Pruebas: `tests/unit/test_absence_cause_ia587.py`, `tests/integration/test_absence_cause_ia587.py`.
