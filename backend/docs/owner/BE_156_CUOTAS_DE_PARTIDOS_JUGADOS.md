# BE-156 · De un partido jugado, solo la última cuota de cada casa

*Pedido del dueño del 28-dic-2026: «son muchas cuotas de varios mercados y varias líneas (…) para desocupar». Eligió la B, la última cuota de cada casa antes del saque: «hagámoslo y
que quede así». Medido ese día en producción, en solo lectura, en uno de cada cuarenta de los 8.761 partidos terminados con cuotas.*

## Qué ocupaban

12,4 de los 58 GB de la base, y cada giga cuenta dos veces: en la base y en la copia que se restaura para probarla antes de cada despliegue con cambios en la base.

| Tabla | Tamaño | Queda |
|---|---:|---:|
| `market.odds_quotes` (todos los mercados) | 9,1 GB | 19 % |
| `market.odds_snapshots` (los cinco de los modelos) | 3,3 GB | 20 % |

**Lo que llenaba no eran las casas, sino las veces:** una cuota se lee muchas veces en los tres días de antes, y cada lectura se guardaba. De cada una había 5,4 filas.

## Qué se queda y qué se va

- **Se queda** la última cuota de antes del saque de cada casa, mercado, línea y lado; la que tomó un pick o una decisión, con su hora; y todo lo de un partido que no se ha
  jugado (aplazado o suspendido).
- **De todas las casas, y no solo de las dos mejores.** La probabilidad del mercado sale de la lista completa de al menos tres casas; con las dos mejores de cada línea, que casi
  nunca son de la misma, no se puede volver a calcular, y con ella se mide si nuestro pronóstico le gana al mercado.
- **Se va** cómo se movió la cuota en esos días. Sigue en las respuestas originales de la fuente (1 GB, no se borran nunca): `scripts.extract_odds_quotes` puede volver a escribirla.
- **No se toca** la probabilidad del mercado (`market.market_consensus`, 2 GB): la memoria de cada partido dice con cuál abrió la semana, y el experimento EXP-E2, que todavía junta
  partidos, necesita la de antes de las alineaciones.

## Cuándo y cómo

**La noche del 2 de cada mes, el mes que ya tiene otro entero detrás.** El mes en curso y el anterior están siempre completos: lo que se mide con la cuota de unas horas antes del saque
mira cuatro semanas atrás. Y la copia del día 1, que se guarda doce meses, tiene todo lo que se va.

| Noche del | Se limpia | Libera |
|---|---|---:|
| 2 de enero de 2027 | Septiembre, octubre y noviembre | 7,3 GB |
| 2 de febrero | Diciembre | 3,1 GB |
| 2 de cada mes | El mes de antes del anterior | Unos 3 GB |

1. Lo hace el mantenimiento diario de la base (`bin/maint.sh`), que es quien puede, aparte y cuando el resto ya ha dicho que está hecho. Solo con `FBI_ODDS_SETTLED=last` y una copia
   probada de ese día, y espera a que acaben las copias, a las 05:35 UTC. Mientras trabaja no arranca ningún despliegue.
2. Copia a una tabla nueva lo que se queda, de 400 en 400 partidos, y comprueba cada tanda contra la vieja: cada fila es una de las suyas, entera, y ningún precio pierde su última
   palabra.
3. La nueva ocupa el sitio de la vieja en un instante y la vieja se borra: el disco queda libre en ese momento. Si alguien está leyendo, espera cuatro segundos como mucho y lo
   intenta más tarde. Si alguien la escribió mientras se copiaba, no cambia nada.

**Antes de empezar mira que cada mes esté en una copia de las que se guardan un año** (la del día 1, comprobada fuera del servidor: `state/offsite-monthly.json`). Si no está, no
toca nada y el dueño recibe el mensaje (OPS-042). Y si un corte dejó una tabla vieja sin borrar, la noche siguiente la borra.

Cada mes deja su línea en `audit.storage_cleanups`, con las filas que se fueron y las que quedan. Tres millones de filas tardan un cuarto de minuto en una máquina de pruebas. Si algo
falla, el dueño recibe un mensaje y la noche siguiente lo intenta otra vez.

**Las condiciones de Seguridad (28-dic-2026):** la primera vez, después del 1 de enero y cuando ella diga que la copia de ese día ha llegado a su sitio y se restaura; con un guion que
primero cuenta y no borra, nunca con un `DELETE` a mano ni dentro de una migración; fuera de las 02:50–05:35 UTC; y sin tocar los originales de la fuente.

```
python -m scripts.db_maintenance prices             # ensayo: cuánto quedaría y cuánto se libera; no deja nada
python -m scripts.db_maintenance prices --confirm   # lo hace
```

## Vuelta atrás

`FBI_ODDS_SETTLED=off` para la siguiente. Lo que ya se fue se rehace desde las respuestas originales, o de la copia del día 1 de cada mes.

## Quién lo lee

- La página de un partido antiguo (`fbi.odds.quote_current`) enseña la última cuota de cada casa antes del saque, la misma antes que después de vaciar: hay prueba. Ya no lleva la
  flecha de «subió» o «bajó» desde la primera.
- `fbi.families.versus`, `fbi.countcal.market` y `fbi.familydecisions.outcomes` leen, al cierre, la última de cada casa: no cambian.
- Lo que se mide 24 horas antes del saque (`versus.REFERENCES`, `h24`; `scripts.ia_counts_ahead`) solo existe para los dos últimos meses.
