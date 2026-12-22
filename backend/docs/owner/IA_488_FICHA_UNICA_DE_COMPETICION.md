# IA-488 · Ficha única de cada competición (primer eje, 4.1 a 4.3)

**Estado (21-dic): probado en local; la consulta medida en producción en solo lectura (200 competiciones en 22 segundos). Sin interruptor ni migración.**

## Qué pasaba

La revisión del primer eje encontró que lo que PrediGol sabía de una competición estaba repartido en cinco sitios, que la base de fichas cubría solo las 104 ligas (sin copas, supercopas, torneos continentales ni de selecciones), que no había nombres alternativos ni confederación de los torneos internacionales, que supercopa y amistoso no se distinguían, que no había fecha de próxima comprobación por competición y que nada avisaba cuando algo cambiaba.

## Qué hace ahora

1. **La base cubre las 200 competiciones seguidas** (`config/competitions/sheets.yaml`, versión 2). De cada una dice:
   - el nombre oficial y los otros nombres (patrocinio, nombre en español, abreviaturas);
   - el tipo: liga, copa, copa de la liga, supercopa, torneo continental, supercopa continental, intercontinental, selecciones, eliminatorias o amistosos;
   - la confederación (también la de los torneos internacionales, que el país «World» no daba) y quién la organiza;
   - en las ligas, la división (como en IA-483);
   - cómo se decide la temporada: liga, liga con división en grupos, liga con playoffs, torneos cortos (Apertura y Clausura), grupos y eliminatorias, fase liga y eliminatorias, eliminatorias, partido único; si los cruces son a partido único o a ida y vuelta; la fase final en una frase;
   - si hay tabla anual o promedios, si las filiales pueden jugar o ascender;
   - las relaciones con otros torneos: la división de arriba y la de abajo, los torneos continentales a los que llevan sus puestos y la supercopa que juega su campeón;
   - la fuente oficial y la fecha de su próxima comprobación (dos semanas después de que termine la temporada del proveedor);
   - lo que no se pudo confirmar, en `unconfirmed`. La ficha lo cuenta como hueco, no como dato.
2. **La ficha única** (`fbi.competitions.card`): la ficha, el reglamento (si está escrito: puntos, fases, desempates, zonas y fuentes con su fecha) y lo que el proveedor da de la temporada (fechas, equipos, rondas, partidos jugados y por jugar, la tabla). De cada estadística dice si el proveedor la da para esa competición: disponible (9 de cada 10 partidos o más), parcial, ausente o sin partidos para medirla. Lo ausente se dice ausente; nunca se rellena.
3. **La vigilancia diaria** (`watch`): cada mañana, después del informe de Telegram, un segundo mensaje con lo que hay que volver a leer: una ficha vencida, una temporada nueva que el reglamento no cubre, una liga que juega en los próximos 14 días con sus zonas sin revisar, una tabla cuyas palabras del proveedor cambiaron desde su revisión, una liga cuyos equipos no son los del reglamento. Si no hay nada, no llega mensaje.

```
python -m scripts.ia_competition_sheets card --league 239   # la ficha de una competición
python -m scripts.ia_competition_sheets card --json          # todas, con los conteos
python -m scripts.ia_competition_sheets watch                # lo que hay que volver a leer hoy
```

## Medido en producción (21-dic, solo lectura, con las zonas de IA-487)

- Ficha: 200 de 200; confederación en 199 (los amistosos de clubes no tienen una); formato en 198; fuente oficial en 199; 100 con algún campo sin confirmar.
- Lo que el proveedor da en los partidos de los últimos 60 días, por competición: estadística de equipo disponible en 117 (parcial en 32, ausente en 6); córners y tiros, 84 disponibles y 56 ausentes; faltas, 78 y 62; tarjetas, 85 y 56; jugadores, 79 y 60; alineaciones, 102 y 22; 45 competiciones sin partidos en la ventana. Goleadores en 139, asistentes en 138, porterías a cero en las 104 ligas.
- La vigilancia de hoy encuentra una cosa: la Ligue 1 juega su temporada 2026-27 y su reglamento escrito es el de 2025-26.

## Comprobado en local

- Pruebas nuevas (`tests/unit/test_competition_card_ia488.py`): la base completa y coherente, cómo se cuenta lo que da el proveedor, la ficha con y sin reglamento, la vigilancia; y las de IA-483 con la versión 2.
- `ruff`, `mypy` y el mapa de consumidores.

## Lo que no hace

- No escribe los reglamentos que faltan (188 de 200): es el bloque siguiente del eje.
- No cambia la crónica ni lo que ve el lector: la ficha es para Intelligence y para el dueño.
- La base es de Intelligence (`review_state: annotated`); cotejarla con el documento de cada organizador es otra revisión.
