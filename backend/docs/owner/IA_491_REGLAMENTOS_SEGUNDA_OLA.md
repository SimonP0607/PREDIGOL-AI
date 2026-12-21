# IA-491 · Reglamentos escritos: segunda y tercera ola (primer eje, 4.1 y 4.2)

**Estado (21-dic): probado en local y comprobado en producción en solo lectura contra las tablas del proveedor. Sin interruptor ni migración.**

## Qué hace

Veintinueve reglamentos 2026-27 más, en dos tandas: trece de primeras divisiones europeas que juegan ahora o vuelven en enero, y dieciséis de segundas y terceras divisiones, la WSL y Japón y Tailandia. Cada uno está leído en el documento oficial de la temporada. La regla es la de IA-489: solo queda activo el reglamento cuya tabla calculada coincide fila por fila y en el mismo orden con la del proveedor.

| Competición | Documento | Estado |
|---|---|---|
| Bundesliga de Austria | Bundesliga, Spielbetriebsrichtlinien (7-oct-2026) y ÖFB, Meisterschaftsregeln (1-jul-2026) | Activo (fase regular y tabla final) |
| Super League de Suiza | SFL, Reglement Spielbetrieb (18-nov-2026) | Activo |
| Superliga de Dinamarca | Divisionsforeningen, Turneringsregler 2026-2027 | Activo |
| Czech Liga | LFA, Rozpis 2026-2027 y Soutěžní řád FAČR | Activo |
| HNL de Croacia | HNS, Propozicije SuperSport HNL 26-27 | Activo |
| efbet League de Bulgaria | BFU, Naredba 2026/27 | Activo |
| Premier League de Ucrania | UPL, reglamento 2026/27 (27-ago-2026) | Activo |
| Ekstraklasa | Ekstraklasa, Podręcznik 2026/2027 (Regulamin PZPN de 14-may-2026) | Activo |
| NB I de Hungría | MLSZ, Versenykiírás 2026-2027 | En sombra: empates en otro orden |
| SuperLiga de Serbia | Propozicije SLS 26-27 | En sombra: la tabla final ordena distinto a los empatados |
| 1. Division de Chipre | CFA, Prokiryxi 2026/27 | En sombra: la tabla no se pudo comparar |
| Ligat Ha'Al | IFA, reglamento de agosto de 2026 | En sombra: un club tiene 9 puntos menos en la tabla del proveedor (sanción sin leer) |
| Premier League de Rusia | RFS, Reglament 2026-2027 | En sombra: empates en otro orden |
| Championship y League One de Escocia | SPFL Rules (29-jul-2026) | Activos |
| League One y League Two | EFL Regulations 2026/27 v3.1 | Activos |
| National League | FA Handbook 2026-27 (secciones 21 y 27) y EFL Regulations | Activo (su playoff 2026/27 no está publicado: hueco declarado) |
| 3. Liga | DFB, Spielordnung (1-jul-2026) y Statut 3. Liga | Activo |
| Challenger Pro League | RBFA, libros P y B | Activo |
| Niké liga de Eslovaquia | SFZ, Rozpis 2026-27 y Súťažný poriadok | Activo |
| J1 (temporada 2027 del proveedor), J2 y J3 | J.League, reglamentos de partidos y de la liga | Activos |
| Thai League 1 | FA Thailand, reglamento 2569/70 | Activo |
| Segunda Liga de Portugal | Liga Portugal, Regulamento 2026/27 | En sombra: empates en otro orden |
| TFF 1. Lig | TFF, Statü 2026-2027 | En sombra: un club con 2 puntos menos (sanción sin leer) y la tabla del proveedor con una jornada menos |
| Eerste Divisie | KNVB, reglamentos 2026-27 | En sombra: durante la temporada se ordena por puntos perdidos, que no está escrito |
| FA WSL | WSL Handbook 2026/27 | En sombra: un club con 3 puntos menos (sanción sin leer) |

**Sin documento publicado** (no se escriben): Liga I de Rumanía (solo la página de la LPF con el formato, sin desempates ni reparto de puntos), Indian Super League y Premier League de Egipto.

## Comprobado en producción (21-dic, solo lectura)

`scripts.competition_tables check` contra la tabla del proveedor del día: las veinte activas, idénticas fila por fila y en el mismo orden (Austria, Suiza, Dinamarca y Chequia también en su tabla final); las nueve en sombra, con la diferencia de la tabla de arriba.

## Lo que no hace

- Las fases tras la división (grupos por el título y por la permanencia) llevan las etiquetas de ronda que se esperan del proveedor: se comprueban cuando empiecen.
- Los playoffs contra la segunda división y por Europa no se escriben como fases mientras no se conozcan sus etiquetas: quedan en la nota de la zona y como hueco declarado.
