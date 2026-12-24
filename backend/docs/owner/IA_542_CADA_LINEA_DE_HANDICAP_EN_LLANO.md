# IA-542 · Qué pide un hándicap asiático, dicho en llano para todas las líneas

**Estado (24-dic-2026): construido, probado contra la liquidación real y medido en producción en solo lectura. Sin interruptor y sin migración.**

Sigue a IA-541 (el porqué del pick). El primer pick real que la vista previa del dueño mostró con su justificación completa fue un +2,25, y su frase decía solo «La selección es Eskişehirspor con un hándicap asiático de +2,25 goles». IA-541 escribía la frase en llano hasta ±1,5.

## Qué cambia

| Línea | Antes | Ahora |
|---|---|---|
| +2,25 | «La selección es X con un hándicap asiático de +2,25 goles.» | «La selección pide que X no pierda por más de un gol; si pierde por dos, sale a medias.» |
| −2 | «La selección es X con un hándicap asiático de −2 goles.» | «La selección pide que X gane por tres goles o más; si gana por dos, queda sin efecto.» |
| −2,75 | Igual que arriba | «La selección pide que X gane por cuatro goles o más; si gana por tres, sale a medias.» |
| +1,5 | «…no pierda por dos goles o más: le vale ganar, empatar o perder por uno.» | «La selección pide que X no pierda por más de un gol.» |
| ±0,5 | Como una victoria o un «no pierde» | Igual |

## La regla, una sola para todas las líneas

Cuenta la diferencia de goles del equipo elegido más su línea.

| Resultado de esa suma | Qué pasa con la selección | Cómo se dice |
|---|---|---|
| Medio gol o más | Sale entera | «gane por dos goles o más», «gane», «no pierda», «no pierda por más de un gol» |
| Un cuarto | Sale a medias | «…; si pierde por dos, sale a medias» |
| Cero | Queda sin efecto | «…; si gana por uno, queda sin efecto» |
| Un cuarto por debajo | Se pierde la mitad | «…; si empatan, se pierde la mitad» |

Una línea que no va de cuarto en cuarto conserva la frase general.

## Comprobado

| Qué | Resultado |
|---|---|
| Las 33 líneas de −4 a +4, con cada diferencia de −8 a +8 y para los dos lados, contra `fbi.picks.settlement` | Ninguna diferencia |
| Selecciones de hándicap con porqué en producción (5 días) | 616, con líneas de −4,5 a +4,5 |
| Con la frase general antes de este cambio | 117 (las de más de ±1,5) |
| Con la frase general ahora | 0 |

## Dónde está

- `backend/src/fbi/picks/why.py`: `handicap_rule`, `_handicap`, `needs`.
- Pruebas: `backend/tests/unit/test_handicap_needs_ia542.py` y las frases de `test_pick_justification_ia541.py`.
