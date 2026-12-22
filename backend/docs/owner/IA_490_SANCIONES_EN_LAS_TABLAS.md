# IA-490 · Las sanciones de puntos cuentan en las tablas (primer eje, 4.3)

**Estado (21-dic): probado en local y comprobado en producción en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

La tabla que ve el lector se calcula con el reglamento escrito, pero el cálculo no sabía restar una sanción de puntos. Por eso tres reglamentos de IA-489 quedaron en sombra: su tabla calculada daba más puntos que la oficial a un club sancionado.

## Qué hace ahora

El archivo de decisiones de cada competición (`config/rules/<liga>/decisions/<temporada>.yaml`) admite sanciones: club, puntos, fase de la tabla, fuente, fecha de la decisión y evidencia. El cálculo suma esos puntos al club; sus resultados quedan como están. Si una sanción nombra una fase que el reglamento no tiene, o un club que no juega esa fase, no se aplica y se avisa.

Sanciones escritas, cada una con su fuente oficial:

- **Southampton, Championship: −4.** Comisión disciplinaria independiente, 19-may-2026 (espionaje de entrenamientos); el panel de arbitraje desestimó la apelación el 20-may (comunicados de la EFL).
- **Juve Stabia, Serie B: −2 y −2.** Tribunale Federale Nazionale, 28-may-2026 (incumplimientos administrativos) y 24-sep-2026 (documentación de los nuevos dueños); la Corte Federale d'Appello confirmó la segunda el 10-nov (comunicados de la FIGC).
- **Anderlecht, Pro League: −1.** El Consejo Disciplinario anuló su punto del 1-1 en Brujas del 8-nov-2026 porque inscribió cinco jugadores formados en Bélgica en lugar de seis. Los dos clubes apelaron al tribunal arbitral belga: hay que volver a leerla cuando decida.

Con ellas, los tres reglamentos pasan a activos.

## Comprobado en producción (21-dic, solo lectura)

`scripts.competition_tables check`, con las sanciones: Championship 24 filas, Serie B 20 y Pro League 18, idénticas a la tabla del proveedor y en el mismo orden.

## Lo que no hace

- La nota del lector sobre «resultados decididos fuera de la cancha» no cuenta las sanciones: una sanción no es un resultado.
- Solo resta en las tablas de fase. Las tablas anuales y los promedios no las aplican todavía, y ninguna de las tres ligas los usa.
