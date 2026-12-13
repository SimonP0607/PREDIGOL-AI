# IA-362 · Una zona que el proveedor pone en más puestos de los que da el reglamento

**Estado (13-dic): probado en local.**

## Qué pasó

En la ventana de `FBI_CONTEXT_PLACES` del 13-dic (10:42–11:08 UTC) leí a mano las frases de plaza exacta de las primeras crónicas de lectores. Una era falsa: «SKN ST. Polten es 13.º en la tabla, con 3 puntos de margen sobre los puestos de descenso directo». El margen real era de 7 puntos. Por la regla anunciada, el interruptor volvió a `shadow`.

**Por qué.** El proveedor marca como descenso el 14.º, el 15.º y el 16.º de la 2. Liga de Austria. Desde la temporada 2026-27 bajan solo dos: las cuatro Regionalligen juegan dos eliminatorias por dos plazas, así que «en principio hay dos descensos deportivos».

Fuentes, leídas el 13-dic:

- Wikipedia en alemán, «2. Liga (Österreich)», que cita el reglamento de la liga del 1-ene-2026.
- sportsbusiness.at, «ÖFB reformiert Aufstiegssystem zur 2. Liga».

**No lo trajo el interruptor.** Con `shadow`, la misma frase decía «con 3 puntos de margen sobre la zona de descenso», igual de falsa. El error está en la tabla del proveedor.

## Qué hace ahora

Hay una lista con fuente y fecha, por liga y temporada (`ZONE_PLACES`), con el número de puestos que tiene una zona cuando el proveedor marca más. Las palabras de la zona se quedan solo en esos puestos, contados desde su extremo de la tabla (el descenso, desde abajo), y se quitan de los demás (`with_zone_places`). En la 2. Liga de Austria:

- el 14.º ya no está «en zona de descenso»;
- la distancia al descenso se cuenta hasta el 15.º;
- el 15.º y el 16.º siguen en descenso.

Solo se quitan puestos, nunca se añaden. Lo demás de la tabla no cambia.

## Comprobado

- **En local:** pruebas unitarias con la tabla real del proveedor (13-dic): St. Pölten pasa de 3 a 7 puntos de margen, el 14.º queda sin zona y a 4 puntos del descenso, y el ascenso no cambia. Una zona marcada en tantos puestos o menos se lee como está. Las pruebas de IA-358 siguen aprobadas.
- **Revisión de otras ligas.** Comprobé el número de puestos de descenso de las ligas con partidos en los próximos cinco días contra su reglamento de 2026-27, usando Wikipedia y las ligas: Bélgica (primera y segunda), Japón, Turquía (segunda), National League South, WSL, Serie A femenina y Croacia. Coinciden con el proveedor. Antes de otra ventana se revisarán todas las ligas con partidos en esos días, también los puestos de ascenso.
