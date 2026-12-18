# IA-358 · Una zona que la competición no tiene esta temporada no se cuenta (13-dic-2026)

Corrección de lo que veían los lectores, en su propio PR, después del de la tabla del código (IA-351 a IA-353, IA-357).

## Qué encontré

Al revisar a mano las frases de tabla de la Superliga india (ISL), el proveedor pone «Relegation» al 13.º de su tabla de 2026-27. Esta temporada **no hay lucha por el descenso**: Diamond Harbour FC, ascendido, no ocupó su plaza y queda último por defecto. Lo dicen Outlook India («there will be no conventional relegation battle during the season», 10-oct-2026) y Sunday Guardian (5-sep-2026); lo leí el 13-dic.

Las crónicas de lectores del 5 al 12-dic dijeron, por ejemplo:

- «Inter Kashi es 13.º, en zona de descenso»;
- «Kerala Blasters recibe a Churchill Brothers..., en un partido entre dos equipos que están en la zona de descenso»;
- «Mumbai City está a 1 punto de la zona de descenso y juega para evitarla».

## Qué cambia

- **Una lista con fuente y fecha** (`WITHHELD_ZONES`, en `fbi.ai.context`): por liga y temporada, las zonas que el proveedor pone y la competición no tiene. Hoy, una: el descenso de la ISL 2026-27.
- **Esas palabras se quitan antes de leer la tabla** (`without_zones`, en el paquete): de esa zona no se dice nada, ni la zona, ni la distancia a ella, ni la pelea por ella. Lo mismo en lo que el partido cambia en la tabla y en los escenarios.
- **Solo se quitan zonas, nunca se añaden.** Una zona nueva necesitaría su reglamento (el sistema de reglas de IA-072 y tu cotejo); quitar una que sabemos falsa solo dice menos.

## Lo que no cambia

- Las plazas de playoff de la ISL siguen como están (del 1.º al 6.º).
- La tabla que muestra la web (sus palabras del proveedor) es de backend/UX; se lo anoto.

## Anotado para backend

- El proveedor llama «East Bengal II» al East Bengal de la ISL y así sale en la crónica («East Bengal II es 9.º en la tabla»). Corregir el nombre es de la ingesta.

## Cómo se probó

- Pruebas nuevas con la tabla real de la ISL del 12-dic: el 13.º sin zona ni presión de descenso; del 9.º al 12.º sin distancia a una zona que no existe; las plazas de playoff, igual; la temporada anterior no se toca.
- Las pruebas de tabla de los lotes anteriores, sin cambios.
