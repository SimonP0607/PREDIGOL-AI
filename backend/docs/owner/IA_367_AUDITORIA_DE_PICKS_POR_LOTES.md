# IA-367 · La auditoría diaria de los picks, por lotes

**Estado (13-dic): probado en local. Falta medirlo en el servidor, en solo lectura, antes de fusionar.**

## Qué pasa

El trabajo `research_monitor` corre cada día a las 07:05 de Bogotá. Según la medición de PM del 13-dic (`claude/COORDINACION_PM_A_SESIONES_20261213.md`), es el que lleva al worker a su tope de 3 GiB: sube unos 2,2 GiB en cada corrida.

La causa está en la auditoría de los picks en sombra (`fbi.research.pick_audit.audit_picks`):

- Leía de una vez todos los picks liquidados: 568.495 el 13-dic.
- Cada grupo (todos, por banda de cuota, por mercado, por segmento y por modelo) guardaba una entrada por pick y por medida: unos 25 millones de pares.

## Qué hace ahora

- Lee los picks por lotes de 5.000, con un cursor del servidor.
- Cada grupo guarda sumas por partido (`Clustered`, `PerMatch`). Su memoria crece con los partidos (unos 7.000), no con los picks.
- Las cifras son las mismas. El error agrupado por partido es la misma suma de las desviaciones de cada partido: su suma menos su número de picks por la media. Solo cambia el redondeo en las últimas cifras.
- `AuditResult.picks` queda vacío en la auditoría diaria. Nadie lo leía: la memoria y las propuestas usan las cifras del grupo.

## Comprobado

- Una prueba compara, con picks inventados (de 1 a 20.000 picks en hasta 900 partidos), las cifras de los grupos nuevos con las del grupo de antes, copiado en la prueba. Coinciden hasta 1e-9.
- Otra prueba comprueba que la memoria de un grupo crece con los partidos y no con los picks.
- La prueba de integración de la definición única del CLV corre ahora también la auditoría diaria con su cursor del servidor.
- Pruebas de investigación y evolución (unitarias y de integración). `ruff` y `mypy`, limpios.

## Falta

Medir en el servidor, en solo lectura y en un proceso aparte, la memoria y las cifras de la versión de antes y de la nueva sobre los mismos picks. Se hará en un momento tranquilo, sin cadena de despliegue.

## Riesgo y vuelta atrás

- No cambia ningún modelo, regla de picks, probabilidad, umbral ni interruptor. No cambia nada que vea el lector. Sin migración.
- Vuelta atrás: revertir el commit.
