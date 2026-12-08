# IA-316 · Las plazas que la auditoría de 25 ligas encontró mal (6-dic-2026)

**Qué es.** Antes de encender `FBI_CONTEXT_PLACES`, la auditoría compara puesto por puesto lo que dicen las zonas del lector (stakes-v5) y las plazas (stakes-v6) con las palabras del proveedor. Hoy la hice en solo lectura sobre los datos de producción, con el código de `main`, que ya lleva IA-309 e IA-312:

- las 25 ligas con más partidos en los próximos tres días;
- todas las ligas seguidas de 19 países donde están los casos exigidos: Dinamarca, filiales, tablas partidas, cuadrangulares, playoffs, ascensos, descensos, promociones y plazas internacionales.

**Lo que encontró mal.**

| Liga | Qué decía | Qué es |
| --- | --- | --- |
| 1. Division de Dinamarca | Del 1.º al 6.º, «playoff» (v6) y «zona de ascenso» (v5); del 7.º al 12.º, «relegation_playoff» y «zona de descenso». Los lectores ya leían lo segundo | Es una tabla partida en dos mitades: «Promotion Play-offs» y «Relegation Playoffs». Ningún puesto es todavía una zona |
| Challenger Pro League de Bélgica | Del 2.º al 5.º, «ascenso directo» | Es el playoff de ascenso: «Promotion - Challenger Pro League (Promotion)», al lado del ascenso directo del 1.º |
| Liga Portugal 2 | El 3.º, «playoff», y el 5.º, sin zona | Sporting CP B (1.º) y Benfica B (4.º) no pueden subir. Sus plazas pasan al siguiente: el 2.º y el 3.º suben directos y el 5.º juega el playoff |
| Primera Nacional de Argentina | El 1.º de cada grupo, «ascenso directo» | Juega la «Super final» por el primer ascenso; el que la pierde va al reducido |

Dos casos que no son plazas equivocadas para ningún lector:

- **Tablas por periodos de la Eerste Divisie.** Sus ganadores salen con «ascenso», pero ningún paquete lee esas tablas: los 13 partidos de 7 días leen la «Regular season».
- **Tabla anual argentina.** «LIBC» (Libertadores) no se nombra y queda sin plaza, lo que es una falta de nombre y no un error. Además, ningún paquete la lee.

**Qué cambia.**

- **Tabla partida en dos mitades:** se reconocen también «Promotion Play-offs» + «Relegation Playoffs». En una segunda división, ni siquiera el líder conserva zona.
- **«Promotion - X (Promotion)»** al lado de un ascenso directo es playoff, nombre la liga que nombre.
- **Una final** («Super final») es una fase eliminatoria, no un ascenso directo.
- **Plazas que ceden los filiales:** el paquete pasa a `stakes` los filiales de la tabla. Las palabras de ascenso del proveedor, de mejor a peor, se dan por orden a los equipos que sí pueden subir. No se mueve nada más: el descenso se lee por puesto. Si la tabla ya estaba redactada para los equipos que pueden subir (con un hueco donde va el filial), se lee tal cual.

**Comprobado sobre los mismos datos, `main` frente a la rama.** Las únicas diferencias son las cuatro de la tabla de arriba. Ninguna otra liga ni otro puesto cambia.

**Lo que no cambia.** `FBI_CONTEXT_PLACES` sigue en sombra. Se encenderá solo con IA-309, IA-312 e IA-316 desplegados, una auditoría repetida con el código desplegado que dé 0 plazas equivocadas y una ventana anunciada.
