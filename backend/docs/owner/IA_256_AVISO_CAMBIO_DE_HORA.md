# IA-256 · El aviso «La hora de inicio cambió después de elegir la selección»

Lo señaló el dueño el 2-dic-2026 en una captura de *Picks del día*. Causa encontrada, medida y corregida.

## Qué pasaba

La revisión por reglas (`rules-review-v1`) comparaba los cambios de hora de `core.fixture_kickoff_changes` con el momento de la elección (`selected_at`), pero ese momento no se le pasaba nunca: valía «sin dato» y, con «sin dato», **todo** cambio visto alguna vez contaba como posterior a la elección. Un partido cuya hora cambió el lunes y cuyo pick se creó el martes salía con el aviso. La hora que mostraba el proveedor no estaba mal; lo mal era la comparación.

## Cuánto pesaba (producción, solo lectura)

- 14 días: 38.879 de 108.125 revisiones por reglas llevaban el texto; 10.816 de ellas eran rebajas con ese aviso como motivo; 550 picks distintos. El 97 % de los picks con el aviso no tenía ningún cambio posterior a su creación.
- 3 días: 8.100 revisiones con el aviso, 7.754 falsas (el cambio se vio antes de crear el pick). Si el aviso falso no se hubiera emitido, 1.661 rebajas habrían sido aprobaciones; las 2.029 rebajas restantes y los 1.091 rechazos se mantienen por otros motivos.

Impacto en el producto: ninguno visible, porque todavía no hay picks cualificados públicos; sí contaminaba la revisión en sombra, las rebajas medidas y las lecturas que usan `kickoff_changed` como señal de error de ejecución.

## Qué cambia

`rules-review-v2`. Un cambio de hora solo cuenta si se observó **después** del momento de la elección:

1. `selected_at`, si el candidato lo trae;
2. si no, la hora de la cuota revisada (`price_at`): esa cuota se cotizó después de todo cambio visto antes, así que ya refleja la hora vigente;
3. sin ninguno de los dos no hay con qué comparar y **no se afirma nada**.

Sube la versión porque cambia la lógica de decisión; las revisiones antiguas no se modifican (la tabla es de solo añadir) y el consumidor de `engine_version` solo compara con la versión vigente.

## Lo real no se esconde

Un cambio de hora posterior a la selección sigue apareciendo: en la revisión (con el aviso, ahora cierto) y, en la explicación guardada del pick (IA-254), como dato de auditoría `cambio_de_horario` — «es un dato de auditoría, no un argumento deportivo». La explicación ya contaba solo los cambios posteriores a la decisión, así que no hacía falta tocarla.

## Cómo se prueba

5 pruebas unitarias (cambio visto antes de la cuota: sin aviso; después: con aviso; `selected_at` manda sobre la cuota; sin momento: no se afirma; la versión subió) y las pruebas de integración de la capa de decisión, el prefiltro, el orquestador y el laboratorio (108 verdes).

## Todavía no desplegado

Hecho en código. Tras el despliegue se medirá la proporción de revisiones con el aviso (debe caer cerca del 4 % real observado) y se informa.
