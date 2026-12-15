# IA-391 · La zona de cada fila de la tabla, como la cuenta la lectura

**Estado (15-dic): probado en local y medido en producción en solo lectura. Sin interruptor ni migración. Lo pidió UX/UI (`claude/RESPUESTA_UX_A_INTELLIGENCE_CONTRATOS_20261215.md`, punto 4).**

## Qué pasaba

- La web marca cada fila de una tabla con las palabras del proveedor (UX-325: verde si clasifica o asciende, azul si es promoción o playoff de permanencia, rojo si desciende).
- La lectura y la crónica cuentan la zona que da el reglamento de la temporada, con las correcciones de Intelligence: temporadas revisadas (IA-375), palabras de la revisión (IA-379), zonas que la temporada no tiene (IA-358), puestos de cada zona (IA-362), filiales que no ascienden (IA-312, IA-316), tablas partidas (IA-299, IA-356) y grupos con el mismo nombre (IA-348).
- La misma tabla podía marcar «asciende» en una fila de la que la crónica dice «en puestos de playoff de ascenso», o una zona en una temporada que nadie revisó, de la que la crónica solo da el puesto.

## Qué hace ahora

- Cada fila de las tablas que sirve la API trae dos campos opcionales:
  - `zone`: `title`, `europe`, `promotion`, `playoff` o `relegation`;
  - `place`: la plaza concreta de stakes-v6 (`ucl`, `uecl`, `promotion`, `playoff`, `relegation_playoff`…), solo con `FBI_CONTEXT_PLACES=on`, como la lectura.
- Llegan en `/competitions/{id}/standings` (cada tabla de `tables` y las filas de `rows`) y en las tablas del centro del partido (`standings_tables`). El perfil del club usa la primera.
- Cada tabla dice si sus zonas se leyeron con el reglamento de la temporada (`zones_reviewed`). Con `true`, una fila sin zona no está en ninguna y las palabras del proveedor no son una zona que pintar (por ejemplo, el 2.º de Croacia, cuya plaza internacional se retiene). Con `false`, ninguna fila trae zona y la web sigue con las palabras del proveedor (UX-325).
- Cada fila se lee con la misma regla que la lectura de ese equipo (`fbi.ai.context.row_zones`, la función `stakes` con las mismas correcciones que el paquete).
- Solo en la tabla de una fase de liga (tabla completa o grupo, asignada a una fase). Una clasificación por periodos, una tabla acumulada (la «Tabla Anual» de Colombia) o una tabla sin fase no traen zona.
- Sin zona: una temporada sin revisar, una tabla cuyas palabras cambiaron desde la revisión, una fila en ninguna zona y un equipo sin partidos ni puntos todavía.
- Una fila sin palabras del proveedor puede traer zona: en Liga Portugal 2, la plaza de ascenso de un filial pasa al siguiente equipo que puede subir (IA-316).

## Medido en producción (15-dic, solo lectura, con el código de la rama)

- 467 partidos de los cinco días siguientes, 934 equipos. Para cada uno se comparó la zona y la plaza de su fila en la tabla del centro del partido con lo que dice la lectura (`stakes_zone`): la del paquete guardado, o la del paquete que se construiría ahora para los 262 partidos sin paquete todavía.
- **933 de 934 iguales** (235 con zona). La única diferencia es correcta: Ham-Kam en el playoff de descenso de la Eliteserien. El centro del partido enseña la tabla de la liga (la fase anterior), y su fila dice 14.º, en puestos de playoff de permanencia. La lectura de una eliminatoria no da zonas.
- 57 competiciones con tabla y 1.248 filas: 303 con zona. Leí a mano las zonas de cada tabla revisada contra las palabras del proveedor y la revisión de su temporada:
  - las zonas retenidas no llegan (HNL, J1, Arabia Saudí, Tailandia, Superliga india, Division 1 de EAU, segunda de Egipto) y la Eerste Divisie solo tiene sus dos ascensos directos;
  - en las tablas partidas solo el líder tiene zona (Escocia, Grecia, Egipto);
  - en Liga Portugal 2, Benfica B y Sporting CP B no tienen zona y sus plazas pasan al 4.º y al 5.º.
- La primera versión daba zona en las cuatro clasificaciones por periodos de la Eerste Divisie («Promotion - Eredivisie (Promotion)» del primero de un periodo leído como ascenso directo; va al playoff). Ahora solo se da en la tabla de una fase de liga. Una prueba falla sin esa regla.

## Qué no cambia

- Ninguna frase de la crónica ni ningún hecho de la lectura: solo se añaden dos campos a las filas de las tablas.
- `description` sigue con las palabras del proveedor.
- La instantánea de forma de las rutas del cliente se reescribió con su motivo (`/matches/{id}/center`, `TableRow`).
