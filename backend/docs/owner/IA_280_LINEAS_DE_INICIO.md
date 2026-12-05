# IA-280 · Las dos líneas de Inicio (C-05 y C-06)

*Segunda auditoría, 4-dic-2026. `home-lines-v1`. Sin modelo: plantillas sobre hechos.*

## Qué resuelve

Inicio pedía dos textos que solo Intelligence puede escribir con respaldo: la línea de **lo que destacó** en cada resultado de las últimas 24 h y el **análisis** de cada partido relevante en juego. Sin ellos, la web los componía o dejaba el hueco.

## «Últimos resultados» — `HomeResult.highlight` / `highlight_en`

Una línea por resultado, la de la **primera regla** que aplica, en este orden:

| Regla | Condición | Ejemplo |
| --- | --- | --- |
| Remontada | el ganador perdía al descanso | «Remontada: Blues perdía 0-2 ante Reds al descanso y ganó 3-2.» |
| Sorpresa | el resultado tenía < 25 % en el cierre real del mercado (`market.near_close_consensus`, Shin), con 3 casas o más | «Sorpresa: ganó Reds, al que el mercado daba un 12 % antes del partido.» |
| Goleada | 3 goles o más de diferencia | «Goleada de Blues ante Reds: 4-1.» |
| Expulsiones | 2 o más líneas `Red Card` del proveedor | «Partido con 2 expulsiones.» |
| Muchos goles | 5 o más | «Partido de 5 goles.» |
| Penaltis | se decidió en la tanda | «Se decidió en los penaltis (4-3).» |

Un resultado sin regla **no lleva línea**: nunca relleno. El cierre del mercado se lee después del partido solo para contarlo; no decide nada.

## «Partidos relevantes» — `HomeRelevant.analysis` / `analysis_en`

«Blues 1-0 Reds (minuto 63). Antes del partido, PrediGol escribió: …» — el marcador del tablero en vivo y la **primera frase del resumen de la crónica de lectores escrita antes del inicio** (la misma regla que conserva la crónica tras el pitido, IA-261, y la misma guardia de continente, IA-262). No se afirma nada nuevo sobre el partido en juego. Sin crónica validada, `null`.

## Interruptor `FBI_HOME_LINES`

- `off` (por defecto): ambos campos `null`.
- `shadow`: solo en la vista previa del dueño (`include_shadow`).
- `on`: lectores.

Activación: se añadirá al kit de interruptores en la siguiente ventana; no está en `ia-switch-sa-20261204`.

## Contrato para UX

Campos opcionales y aditivos en `GET /api/v1/home`: `results.data[].highlight`, `highlight_en`; `relevant.data[].analysis`, `analysis_en`. La web ya declara `highlight?: string | null` y `analysis?: string | null`; con el interruptor apagado llegan `null` y no cambia nada.

## Pruebas

`tests/unit/test_home_lines.py` (orden de reglas, sin línea para un resultado corriente, interruptor) y `tests/integration/test_home_results.py` (sorpresa y expulsiones desde la base, interruptor off/shadow/on, la crónica escrita antes del inicio y nunca una escrita después).
