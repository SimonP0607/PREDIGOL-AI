# IA-267 · Cupos concretos y pelea por el título (stakes-v6)

*Plan de ejecución de la segunda auditoría, requisitos C-04 y C-08. 4-dic-2026.*

## Qué pasaba

stakes-v5 junta Champions, Europa League y Conference en una sola zona «europe» y, si el equipo ya está dentro, no mira lo que tiene a tiro por arriba. Tabla real de la Bundesliga del 4-dic: Dortmund 24, Bayern 23, Friburgo 23, Leipzig 22 (Champions), Leverkusen 22 (Europa League), Bremen 19 («Qualifying»). PrediGol escribió «Bayern pelea plazas internacionales» y «le saca 1 punto a la zona de plazas internacionales» estando dentro.

## Qué cambia (stakes-v6, `fbi.ai.context.Places`)

- **Plaza concreta** de la zona del equipo y de las de al lado: `ucl`, `uel`, `uecl`, `libertadores`, `sudamericana`, `concacaf_cl`, `leagues_cup`, `afc_cl`, `caf_cl`, `title`, `promotion`, `playoff`, `relegation`, `relegation_playoff`. Se lee de las palabras del proveedor, en este orden («AFC Champions League» no es la de la UEFA). Una plaza continental sin nombre es la **Conference League** solo en una tabla de la UEFA que ya nombra la Champions y la Europa League en otras filas (la UEFA tiene tres torneos de clubes); en cualquier otro caso queda `continental`. Nunca se adivina.
- **Pelea por el título**: primera división, puntos aún en juego, y el equipo a ≤ 3 puntos del líder (una victoria) o líder con ≤ 6 de ventaja. Bayern (2.º, a 1) pasa de «plazas internacionales» a **título**; Bremen (6.º, a 5) no.
- `leader_gap`, `lead` y `pressure_place` (la plaza concreta de la pelea continental).
- stakes-v5 no cambia: `pressure`, `zone` y los huecos siguen iguales; v6 va aparte, en `stakes.<lado>.places`.

## Interruptor `FBI_CONTEXT_PLACES`

- `off` (de nacimiento): nada cambia.
- `shadow`: el paquete lleva `places`; la lectura y Inicio siguen con v5 (se compara sin que el lector lo note).
- `on`: los hechos `stakes_zone`, `stakes_gap_up`, `stakes_gap_down` y `stakes_pressure` llevan `place` (y `leader_gap`/`lead` en la pelea por el título), y la presión pasa a `title` cuando corresponde. Las razones de Inicio (`HomeReason` `stakes`) llevan los mismos parámetros (`place`, `leader_gap`, `lead`, y `other_*` del otro lado). El redactor de la crónica sabe qué significa cada código y solo nombra un torneo cuando el hecho lo nombra.

## Contrato para UX (aditivo)

Parámetros nuevos opcionales en los hechos de la lectura y en `HomeReason.params`: `place`, `leader_gap`, `lead`, `other_place`, `other_leader_gap`, `other_lead`. Sin ellos, el texto actual sigue valiendo.

## Vuelta atrás

`FBI_CONTEXT_PLACES=off` con el kit.
