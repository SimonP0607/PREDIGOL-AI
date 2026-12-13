# IA-373 · El triaje de hipótesis lee primero el título

**Estado (13-dic): probado en local con las 46 hipótesis en espera, en solo lectura.**

## Qué pasa

El triaje (`fbi.research.triage`, RP-8.2) agrupa las hipótesis en espera por variable y sentido con reglas de palabras, y archiva como «duplicada» la que dice lo mismo que otra. Cada regla buscaba sus palabras en el título **o** en el texto, por turnos: una regla de las primeras de la lista que encontraba una palabra en el texto ganaba a la regla de la que habla el título.

Lo vi al preparar el triaje del 13-dic (46 en espera, 31 sin triaje, límite 20). De las 26 «duplicadas», 5 se habrían fundido con una hipótesis de sentido contrario o de otra variable:

- «Sobreconfianza del modelo en selecciones contrarias al mercado (cuotas largas, AH y Under)» y «Encoger p_model en cuotas largas … hacia el mercado» se juntaban con «relajar el revisor», porque su texto dice «rechazo» o «penalización».
- «Líneas Over/Under en Primeira Liga: p_model muy por encima del cierre», también con «relajar el revisor».
- «Evaluar un filtro de rechazo por market_against_strong» pide ser más estricto, y se juntaba con lo contrario.
- «Usar el movimiento de precio contra el modelo como feature», con las ausencias no reportadas, que salen en su texto.

## Qué hace ahora

- Todas las reglas leen primero el **título**. El texto solo se lee si ninguna regla lee el título.
- «Filtro de rechazo por X» es la señal X como filtro, igual que «La señal 'X' anticipa pérdidas».
- El movimiento del precio como dato es su propia variable (`price_move_against`).
- «por encima» cuenta como palabra de sobreestimación, igual que «sobre…», «infla…» o «calibr…».

No cambia nada más: ni los destinos, ni las reglas de archivo, ni el límite de experimentos, ni cómo se aplica (solo el dueño, con la huella de la propuesta que se le enseñó).

## Comprobado

- Con las 46 hipótesis en espera del 13-dic (título y texto reales, en solo lectura), cambian 6 y las 6 a mejor:
  - #559 y #615 pasan a «encoger hacia el mercado» en las líneas de hándicap y de goles, con #535.
  - #649 pasa a cuotas altas, con #356.
  - #638 pasa a su propia señal como filtro.
  - #582 pasa al movimiento del precio.
  - #126 («los DOWNGRADE del revisor por rumores aciertan menos de lo que sugiere su señal») pasa de «endurecer el revisor» a «relajarlo», que es lo que dice, con #114.
- La propuesta con el código nuevo sale con 5 experimentos (los mismos 5), 16 que se mantienen y 25 duplicadas.
- Pruebas nuevas en `tests/unit/test_triage.py`, con los títulos reales y las palabras de su texto que los desviaban. Fallan sin el cambio. 37 pruebas del triaje, `ruff` y `mypy`, limpios.

## Y la propuesta que espera tu firma

`claude/TRIAJE_HIPOTESIS_PARA_EL_DUENO_20261213.md` (huella `f8d12bf5…`) ya va corregida a mano: deja en espera esas 5 en lugar de fundirlas, y sigue valiendo. Este cambio es para que los triajes siguientes no repitan el error.

## Riesgo y vuelta atrás

- Solo cambia cómo se agrupan las hipótesis en la propuesta. No toca ningún modelo, probabilidad, pick, umbral ni nada que vea el lector.
- Vuelta atrás: revertir el commit.
