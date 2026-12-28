# IA-615 · Tres reglamentos más de las ligas nuevas: Costa Rica, Guatemala y Vietnam

**Estado (28-dic-2026): escrito y probado. Sin migración ni interruptor. Activas: 28 de las 43 de la primera tanda.**

Los tres estaban escritos desde el 27-dic (IA-610) y esperaban a que su tabla se pudiera comprobar.

| Liga | Qué faltaba | Qué se comprobó el 28-dic |
|---|---|---|
| Primera División de Costa Rica (162) | El proveedor deja en su tabla del Apertura a Municipal Liberia, que no juega esta temporada: once filas en una liga de diez, y no se comparaba | Una fila de un club sin partidos en la temporada ya no se compara. Con los diez, la tabla es la misma: puntos, goles y orden |
| Liga Nacional de Guatemala (339) | El proveedor cuenta el Mixco – Comunicaciones como el 1-1 que se jugó | La comisión disciplinaria se lo dio 3-0 a Mixco (acta 16-2026-2027). Nuestra tabla es la de la liga: Mixco, tercero con 38 puntos; Comunicaciones, octavo con 29 |
| V.League 1 de Vietnam (340) | No habían llegado sus partidos | Ya están los 182. El proveedor no da tabla: el lector ve la que se calcula con su reglamento (IA-514) |

Con el reglamento activo, «Formato» y la tabla dicen quién va a copa, quién baja y cómo se desempata, y la crónica cuenta qué se juega cada equipo.

**Las finales, por su nombre.** En Costa Rica, el ganador de la «final de la segunda ronda» juega la Gran Final con el primero de la fase regular, si no es el mismo club. La crónica ya no dirá que en la primera se juega el título.

## Lo que sigue en espera

El Salvador (una derrota de despacho sin documento), Honduras (se comprueba con el Clausura, en enero), Taiwán (falta un resultado) y Marruecos (la circular de descensos). Y las once sin documento. Fecha: hasta el 5-ene (`config/competitions/review_calendar.yaml`).

## Después del despliegue

`docker exec -w /app predigol-worker python -m scripts.ia_rules load`
