# PM-13-06 · Las copias y el disco del servidor, al cerrar el plan

*Plan Maestro PM, tarea PM-13-06. La política del 20-nov-2026, con sus porqués, está en `backend/docs/owner/PM_13_06_POLITICA_VOLCADOS_Y_CACHE.md`
(DOC-011). Aquí va lo que rige hoy y lo que falta decidir del disco. Leído en el servidor el 26 y el 27-dic-2026, en solo lectura. Las horas son UTC.*

## 1. Las copias, tal como están

| Qué | Dónde | Cuánto se guarda | Quién lo decidió |
|---|---|---|---|
| Volcado de cada noche y de cada despliegue con migración | Servidor | Dos como máximo: el último que pasó la prueba de restauración y el más nuevo (9,5 GiB). `BACKUP_KEEP_DAILY=1` desde el 25-dic a las 21:28; solo hay más durante una prueba, o si R2 no contesta (OPS-036) | Dueño, 25-dic |
| El de cada noche, cifrado (los de despliegue no salen del servidor) | R2 | 15 días los diarios, 57 los semanales y 396 los mensuales | Dueño, con la guía de R2 |
| El de cada domingo por la noche, bajado de R2 el lunes a las 15:00, comprobado y abierto con la llave | PC del dueño | Los 4 más nuevos y el más nuevo de cada uno de los 3 últimos meses | Dueño y Seguridad, 18-dic |
| Recuperación a un minuto (PITR) | R2 | 4 copias completas y su registro continuo | Seguridad, 22-dic |
| Datos originales de la fuente (RAW) | Servidor y R2 | Siempre | Política de almacenamiento, 26-oct |
| Caché de compilación | Servidor | 4 GB como mucho; se poda tras cada despliegue | Automático |

**Falta:** borrar del servidor lo que sobra de octubre, la importación del 9-oct (1,5 GiB) y un volcado a medias (0,2). Seguridad lo hace cuando el
dueño haya guardado sus dos llaves.

## 2. El disco: con lo que viene, cabe hasta mediados de enero

Cada despliegue con migración prueba antes a restaurar la copia. Mientras dura hace falta sitio para el volcado nuevo, para una segunda base entera y para
3 GB más. Cuando no quepa, la prueba queda «omitida» y no hay copia probada: los despliegues con migración o con cambios en `deploy/vps` **se paran ese mismo
día**, y los de solo código, en cuanto la última copia probada cumple 12 horas.

| Qué | 27-dic, 20:10 |
|---|---:|
| Base | 57,1 GiB |
| Libres, con dos volcados | 96 GiB |
| Lo que sobra durante la prueba | 31 GiB |
| Lo que crece la base al día | de 0,3 a 0,6 GiB, que cuentan dos veces: en la base y en su copia |

Las 112 ligas que el dueño pidió el 27-dic (IA-604) entran entre el 29-dic y el 6-ene, con dos o tres temporadas de historia. Con ellas, PM calcula que
cabe hasta mediados de enero: entre el 11 y el 21, según el ritmo. El monitor avisa 14 días antes de que deje de caber (#1114).

| Salida | Qué da | Qué cuesta |
|---|---|---|
| Ampliar solo el disco del plan actual («Storage Extension» de Contabo) | Hasta el doble, 400 GB, sin mudanza y en 24 horas | El precio solo sale en el panel del dueño |
| Pasar al plan siguiente (Cloud VPS 8) | 300 GB, 8 núcleos y 24 GB de memoria. La mudanza conserva los datos y la IP, con un reinicio corto | 12,70 € al mes en vez de 7,06, sin IVA, a 24 meses, más el cargo de la mudanza. No se puede volver a uno menor |
| Sacar a R2 las cuotas de octubre y noviembre (9 GiB) | Dos o tres semanas | Céntimos al mes. Hay que programarlo, porque algo las lee cada día, y repetirlo |

Precios y condiciones leídos el 27-dic en contabo.com/en-us/pricing y en la ayuda de Contabo (artículo 103000269700). Lo decide el dueño.

## 3. Lo que ya se ganó, y lo que ocupa

El 24-dic la prueba pedía 1,1 veces la base más 5 GiB, y habría dejado de caber entre el 8 y el 16-ene. El 25-dic se ganaron unas dos semanas con dos cambios:

- **Un volcado local menos** (4,7 GiB): el de cada noche está en R2 y la recuperación a un minuto cubre lo demás.
- **La prueba pide la base y 3 GB,** no 1,1 veces la base más 5 (7,6 GiB). La copia restaurada ocupa el 93 % de la base: ocho pruebas, del 22 al 24-dic.

Quedan dos alivios pequeños: la caché de compilación, a 3 GB o vacía (de 1 a 3,4 GiB), y lo que sobra de octubre (1,7).

**Qué ocupa y qué crece** (24-dic, 16:32). Al día, en los 14 días anteriores: 145 MiB los precios, 113 la IA, 101 los pronósticos y las decisiones de
Intelligence, 38 los rasgos y 33 los picks. Las cinco tablas más grandes son el 45 % de la base:

| Tabla | Tamaño |
|---|---:|
| `market.odds_quotes` (octubre, 3,8 GiB; noviembre, 2,9) | 8,9 GiB |
| `features.fixture_features` | 6,1 GiB |
| `ai.match_packets` | 4,4 GiB |
| `market.odds_snapshots` | 3,2 GiB |
| `ai.pick_reviews` | 2,9 GiB |
