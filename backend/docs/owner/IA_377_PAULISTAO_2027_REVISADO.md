# IA-377 · El Paulistão 2027, revisado contra su reglamento antes de empezar

**Estado (14-dic): probado en local. Sin interruptor ni migración.**

## Qué pasaba

Desde IA-375, la lectura y la crónica solo cuentan las zonas de la tabla de las temporadas revisadas contra su reglamento. De las demás dicen solo el puesto. El plan pedía revisar antes de su primera jornada las temporadas que empiezan en enero y febrero.

De las ligas que empiezan en los próximos 75 días, solo una tiene ya su tabla en el proveedor con las palabras de sus zonas: el Campeonato Paulista Série A1 de 2027, que empieza el 10-ene-2027 (liga 475, temporada 2027).

## Qué se revisó

- **Reglamento:** la Federação Paulista de Futebol publicó el regulamento del Paulistão Sil 2027 el 25-nov-2026 («Conheça o regulamento do Paulistão Sil 2027», futebolpaulista.com.br). Son 16 clubes y cada uno juega ocho partidos contra rivales sorteados. Los ocho mejores de la clasificación general pasan a cuartos y los dos últimos bajan al A2 de 2028. Es el mismo sistema de 2026.
- **Las palabras del proveedor** en su tabla del 29-nov-2026 coinciden con el reglamento:
  - del 1.º al 8.º, «Promotion - Paulista (Play Offs: Quarter-finals)»;
  - el 15.º y el 16.º, «Relegation - Paulista A2 (First stage)»;
  - del 9.º al 14.º, nada.
- **Cómo se leen:** del 1.º al 8.º, «zona de clasificación a la siguiente fase» (`playoff`, como la Liga MX o la A-League); el 15.º y el 16.º, «zona de descenso».

## Qué cambia

La temporada (475, 2027) entra en `REVIEWED_ZONES`, con el reglamento citado en el código. Desde la primera jornada, la crónica de un partido del Paulistão podrá contar cosas como «X es 9.º en la tabla, a 1 punto de la zona de clasificación a la siguiente fase». Sin esta revisión diría solo el puesto.

## Comprobado

Pruebas unitarias con una tabla de 16 con esas palabras:

- del 1.º al 8.º se leen como la siguiente fase, el 15.º y el 16.º como descenso, y del 9.º al 14.º no hay zona;
- el 9.º está a un punto del 8.º y el 14.º tiene dos de margen sobre el descenso;
- la temporada 2026 sigue sin revisar.

## Pendiente

La Liga MX sigue en la temporada 2026 del proveedor, que incluye el Clausura de enero. Hoy su tabla muestra el Apertura terminado. Se revisa cuando el proveedor publique las palabras del Clausura: revisarla antes daría por buenas unas palabras que nadie ha leído. Las demás temporadas de enero y febrero todavía no tienen calendario en el proveedor. El worker apunta cada día `ai.packet.zones_unreviewed`, y ahí aparecerán.

## Riesgo y vuelta atrás

Solo añade una temporada leída contra su reglamento. Vuelta atrás: quitar la línea.
