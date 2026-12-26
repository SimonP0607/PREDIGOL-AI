# IA-570 · Los sitios oficiales de los clubes, los resúmenes que no se enseñaban y los lesionados de larga duración

**Estado (26-dic-2026): desplegado a las 19:09 UTC (2:09 p. m. en Colombia), y la lista escrita a las 19:12: 104 direcciones de 103 clubes. Sin migración, sin interruptor y sin cambiar la instrucción de ningún modelo. La lista se deshace con una orden.**

Quinto eje del dueño: «Noticias, investigación y fuentes». Tres cosas que quedaban para cerrarlo, medidas en producción el 26-dic-2026.

## 1. Los sitios oficiales de 103 clubes

Su decisión del 26-dic-2026: «Si añadir todas estas fuentes y entre mas mejor».

- **Qué pasaba.** El Boxing Day, 85 de cada 100 noticias venían de sitios sin nivel. Es el día de las categorías inglesas, donde la noticia la da la web del propio club, y el directorio no tiene ninguna de League One, League Two ni National League. Por eso solo 11 de 364 noticias salían como «Confirmado».
- **Qué cambia.** Entran 103 clubes (104 direcciones: el Dorking Wanderers tiene dos). Lo que un club publica con fecha en su web sobre su propio equipo cuenta como confirmado, igual que ya contaba el de los otros 443. Lo que dice de otro equipo informa y no confirma.
- **Cómo se comprobó cada uno.** Dos pruebas distintas y ninguna es la página del club: una referencia encontrada al buscar (la ficha del club en una enciclopedia o en su liga) y una segunda: la web oficial que Wikidata da al club, la referencia leída a mano, o la dirección de esa referencia, que lleva a esta. De 124 candidatos, 9 ya estaban, 9 eran de aficionados y 3 quedaron sin confirmar: esos no entran.
- **Qué habría cambiado en 14 días.** De esos sitios llegaron 607 datos; 414 hablan de su propio equipo y llevan fecha. Pasarían a confirmados: 295 de quién juega y 43 noticias (de 11 a 54 de 364).
- **Lo ya guardado no se reescribe.** El nivel se fija al guardar el dato.

La lista es un archivo fijado por su huella (`backend/config/sources/clubes_oficiales_2026-12-26.json`), con las dos pruebas de cada sitio. El siguiente lote es otro archivo.

```
python -m scripts.ia_sources_load clubs --supplement                          # plan: qué entraría (no escribe)
python -m scripts.ia_sources_load clubs --supplement --apply --confirm-owner  # escribe el lote (su decisión del 26-dic)
python -m scripts.ia_sources_load clubs --supplement --revert --confirm-owner # deshace el lote y nada más
```

## 2. Los resúmenes en español que no se enseñaban

Cada noticia guarda una frase escrita por PrediGol. Si la frase no está en español (el lector de páginas a veces contesta en italiano o en turco), no se enseña: queda la tarjeta con el jugador, el equipo y la fuente.

El filtro que lo decide usaba una lista de 40 palabras y se dejaba fuera frases en español corriente: «Jugador Uno sigue lesionado», «La fuente lista a Jugador Dos como duda». Y dejaba pasar algunas en portugués.

| Noticias escritas desde el 25-dic (2.677) | Antes | Ahora |
|---|---|---|
| Con su frase en español a la vista | 2.295 (85,7 %) | 2.645 (98,8 %) |
| … de las del lector de noticias (367) | 355 | 367 |

De las 32 que siguen sin frase, 26 están en italiano. En 14 días, además, deja de enseñar 70 frases, 66 de ellas en portugués.

La regla nueva (`fbi.api.services.spanish`) lee las palabras en minúscula, sin nombres propios ni direcciones web, y pide el doble de palabras españolas que de otro idioma.

## 3. Los jugadores que la plantilla guardada no tiene

IA-553 identifica al jugador de cada baja con las plantillas de los dos equipos. Las plantillas que da el proveedor no traen a quien lleva meses lesionado, y de esos son muchas de las noticias.

Ahora, cuando ninguna de las dos plantillas lo tiene, se busca entre los que el propio proveedor ha puesto en ese equipo: su parte de bajas del último año y sus alineaciones oficiales de los dos últimos.

| Bajas y dudas de internet desde el 25-dic (1.926) | Antes | Ahora |
|---|---|---|
| Con el jugador identificado | 1.689 (87,7 %) | 1.770 (91,9 %) |

- Un jugador encontrado así nunca mueve la noticia de equipo: donde estuvo la temporada pasada no dice dónde juega hoy.
- Si la plantilla de alguno de los dos equipos lo tiene, manda la plantilla, como antes.
- Con dos posibles, nadie.

De las que quedan, 16 no nombran a nadie, una docena trae el nombre en tailandés y el resto son jugadores que el proveedor no tiene.

## Lo que no cambia

- Ninguna probabilidad, ningún pick y ninguna cuota.
- La regla de certeza es la de siempre (IA-397 para los clubes, IA-554 para las demás).
- Los derechos: se usa el hecho, nunca el texto de la página.

## Dónde está

- `backend/src/fbi/ai/club_sources.py` (`lot_sites`, `supplement_sites`, `plan_supplement`, `revert_supplement`), `backend/src/fbi/ai/source_registry.py` (`CLUB_SITES`), `backend/scripts/ia_sources_load.py` (`clubs --supplement`).
- `backend/src/fbi/api/services/spanish.py`; la usa `news.own_summary`.
- `backend/src/fbi/ai/web_players.py` (`SEEN_SQL`, resultado `seen`).
- Pruebas: `tests/unit/test_official_sites_ia570.py`, `tests/unit/test_spanish_ia570.py`, `tests/unit/test_web_players_ia553.py`, `tests/integration/test_official_sites_ia570.py`.
