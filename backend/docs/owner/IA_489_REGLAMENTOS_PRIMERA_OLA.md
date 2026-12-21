# IA-489 · Reglamentos escritos: primera ola (primer eje, 4.1 y 4.2)

**Estado (21-dic): probado en local y comprobado en producción en solo lectura contra las tablas del proveedor. Sin interruptor ni migración.**

## Qué pasaba

Solo 12 de las 200 competiciones tenían su reglamento escrito como datos (puntos, fases, desempates, zonas, con la fuente oficial y la fecha). La Ligue 1 jugaba 2026-27 con el reglamento de 2025-26.

## Qué hace ahora

Quince reglamentos nuevos, de las primeras divisiones y segundas con mucha prensa que juegan ahora y de los dos torneos europeos que faltaban, cada uno leído en el documento oficial de la temporada 2026-27:

| Competición | Documento | Estado |
|---|---|---|
| Ligue 1 (2026-27) | LFP, Règlement des Compétitions 2026/2027 (8-sep-2026) | Escrito |
| Ligue 2 | El mismo | Escrito |
| Primeira Liga | Liga Portugal, Regulamento das Competições 2026/27 | Escrito |
| Premiership de Escocia | SPFL Rules (29-jul-2026) | Escrito |
| Eredivisie | KNVB, reglamentos 2026-27 | Escrito |
| 2. Bundesliga | DFL, Spielordnung (6-mar y 4-dic-2026) | Escrito |
| A-League | APL, resumen oficial de las reglas 2026/27 | Escrito |
| Championship | EFL Regulations 2026/27 v3.1 | En sombra: un club tiene 4 puntos menos en la tabla del proveedor (sanción sin leer) |
| Serie B | FIGC, C.U. 25/A y NOIF | En sombra: un club con 4 puntos menos (sanción sin leer) |
| Jupiler Pro League | RBFA, libros P y B | En sombra: un club con 1 punto menos (sanción sin leer) |
| Segunda División | RFEF, normas 2026-2027 | En sombra: ordena distinto a equipos igualados (el desempate durante la temporada no está escrito) |
| Süper Lig | TFF, Statü 2026-2027 | En sombra: el mismo motivo |
| Saudi Pro League | SPL Handbook 2026-27 | En sombra: la comprobación no encontró la tabla que comparar |
| Europa League | UEFA, reglamento 2026/27 | En sombra: el mismo motivo |
| Conference League | UEFA, reglamento 2026/27 | En sombra: el mismo motivo |

**Por qué en sombra.** `FBI_COMPETITION_TABLES` está encendido: la tabla que ve el lector se calcula con el reglamento escrito. Un reglamento al que le falta una sanción mostraría puntos falsos. Por eso solo se escribe como activo el reglamento cuya tabla calculada es idéntica a la del proveedor, fila por fila y en el mismo orden. Los ocho restantes quedan escritos en sombra: no responden a ningún lector hasta que su tabla coincida.

**Super League de Grecia:** no se escribió. El documento de la temporada 2026-27 (número de equipos, playoff y playout, descensos) no está publicado en la web de la liga ni en la de la federación.

## Comprobado en producción (21-dic, solo lectura)

`scripts.competition_tables check` de cada liga contra la tabla del proveedor del día:

- Idénticas, en el mismo orden: Ligue 1 (18 filas), Ligue 2 (18), Primeira Liga (18), Premiership (12, y su tabla final), Eredivisie (18), 2. Bundesliga (18), A-League (12).
- Con diferencias: Championship (un club, 35 puntos del proveedor contra 39 calculados), Serie B (19 contra 23), Jupiler Pro League (31 contra 32), Segunda y Süper Lig (mismos puntos, otro orden).
- Sin tabla comparada: Saudi Pro League, Europa League, Conference League.

## Lo que no hace

- No lee todavía las sanciones de puntos ni el desempate de la Segunda y la Süper Lig durante la temporada: es la siguiente ola.
- No escribe las zonas continentales que dependen de la lista de acceso de la UEFA o de la copa: quedan como huecos declarados en cada reglamento.
