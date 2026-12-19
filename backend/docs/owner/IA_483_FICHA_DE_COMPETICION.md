# IA-483 · La ficha de cada competición y la división de cada liga

*Intelligence, 19-dic-2026. Punto 3 de la cola aprobada por el dueño el 18-dic (Plan Maestro, primer eje: 4.1 ficha y 4.2 base versionada).*

## Qué faltaba

- Lo que se sabe de una competición estaba repartido en cinco sitios: el catálogo, el reglamento codificado, las zonas de tabla revisadas, los formatos y la lista de prioridad. No había una lectura única que dijera «esto se sabe, de dónde y desde cuándo, y esto no».
- Faltaba un dato: la **división**. El número que guarda el catálogo (`tier`) es un nivel de calidad, no la división: el nivel 2 mezcla primeras y segundas. Por eso no se podía escribir la regla «las primeras divisiones primero».

## Qué hay ahora

**1. Una base versionada** (`backend/config/competitions/sheets.yaml`) con la división de las 104 ligas seguidas:

| Dato | Valor |
|---|---|
| Ligas con división | 104 de 104 |
| Primeras divisiones masculinas nacionales | 56 |
| Segundas con mucha prensa (lista inicial) | Championship, 2. Bundesliga, Segunda División, Serie B, Ligue 2 |
| Fuente | La pirámide pública de cada país, anotada por Intelligence |
| Estado | «Anotada»: no se ha cotejado con el documento de cada federación |
| Fecha de la anotación | 19-dic-2026 |
| Próxima revisión | Antes del 1-jul-2027 |

Cada cambio es una versión nueva del fichero; las anteriores quedan en el historial.

**2. La ficha** (`fbi.competitions.sheet`): de cada competición, en una sola lectura, su identidad, su división, si su reglamento está codificado (y por qué no), si las zonas de su tabla están revisadas y **lo que falta**, dicho como tal.

**3. Una herramienta de solo lectura** (`python -m scripts.ia_competition_sheets`): `status` lista las competiciones seguidas con lo que se sabe de cada una; `show --league N` enseña una ficha; `levels` cuenta, día a día, cuántos partidos habría de cada nivel con la regla nueva.

**4. La regla de nivel por división**, apagada (`FBI_LEVEL_BY_DIVISION`):

| Liga | Nivel con la regla |
|---|---|
| Primera división masculina de cualquier país | A |
| Segunda división con mucha prensa | A |
| Las demás ligas masculinas nacionales (segundas, terceras y por debajo) | B como mínimo |
| Ligas femeninas, campeonatos regionales, copas y torneos internacionales | El nivel que ya tenían |

La regla solo sube un nivel, nunca lo baja.

## Qué no cambia todavía

- El interruptor nace apagado. Subir de nivel significa más búsquedas sin corte y más análisis: se enciende después de contar los partidos con `levels` y de pasar la cuenta por la proyección de presupuesto.
- No se ha codificado ningún reglamento nuevo ni revisado ninguna zona: la ficha cuenta lo que hay.
- La ficha no se enseña aún en la consola ni al lector: eso pide un contrato con UX.

## Lo que queda del primer eje

- Cotejar la base con el documento de cada federación (pasar de «anotada» a «revisada»).
- Confirmar con el dueño la lista de segundas con mucha prensa.
- Reglamentos y zonas de las ligas que la ficha marca como «falta».

## Despliegue

Sin migración. Interruptor `FBI_LEVEL_BY_DIVISION`: ausente o cualquier otra palabra, los niveles de siempre; `on`, la regla por división. Lo leen el worker y la API; necesitan reinicio.
