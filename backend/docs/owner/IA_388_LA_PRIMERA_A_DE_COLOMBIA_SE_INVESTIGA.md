# IA-388 · La Primera A de Colombia se investiga en la web

**Estado (15-dic): probado en local y medido en producción, en solo lectura. Sin migración. Solo actúa con el orden de investigación encendido (`FBI_AI_RESEARCH_ORDER`), que sigue apagado hasta su ventana.**

## Qué pasaba

- **Ningún partido de la Primera A de Colombia se buscó en la web en tres semanas:** 0 de los 22 del 24-nov al 16-dic, incluidas la ida (Santa Fe – Bucaramanga, 13-dic) y la vuelta (16-dic) de la final. Sin búsqueda no hay noticias: 0 hechos de la web, y la crónica de la ida (13-dic, 12:47 de Bogotá) solo pudo contar resultados, forma, goles esperados, goleadores y el cara a cara. El dueño buscó el mismo partido en Exa y salieron diez fuentes con el lesionado, los goleadores y la sede de la vuelta.
- **La causa no era el dinero:**
  - La regla que busca siempre, sin topes, los partidos de los grupos 1 a 3 del dueño (Champions y seis ligas, copas continentales, selecciones; IA-016) no incluye a Colombia.
  - Colombia entró en el nivel A del orden de investigación por la decisión D2 del dueño (`research_order.EXTRA_A`), pero ese orden (D1, aprobado el 27-nov) **nunca se encendió**. Sin él, el resto de partidos se ordena por si tiene un candidato a pick, y los de Colombia casi nunca lo tienen.
  - Aun con el orden encendido, un partido de Colombia habría perdido su pasada previa (4 a 6 horas antes) frente a los candidatos: el orden solo reparte los cupos que quedan.
- **Lo que rinde cada nivel** (EXP-E8, 1 a 15-dic, búsqueda y extracción): nivel A, 8,47 hechos confirmados por partido y 171,5 por dólar; nivel B, 0,49 y 17,8; nivel C, 0,20 y 5,2. El nivel A tenía 198 de 212 partidos investigados: 13 de los 14 que faltaban son los partidos de la Primera A de Colombia de esos días.

## Qué hace ahora

Con el orden de investigación encendido:

- **Un partido de la Primera A de Colombia se busca en sus dos pasadas** (la primera del día, desde las 00:05 de Bogotá, y la previa), fuera de los topes, como los de los grupos 1 a 3 (`fbi.ai.cycle.news_covered`).
- **Y la víspera**, entre las 12:00 y las 23:30 de Bogotá, como los del grupo 1 (`fbi.ai.eve_research.EXTRA`). Es lo que pedía D2: buscar el nivel A antes del día del partido.
- Con el orden apagado, todo queda exactamente como estaba.

## Qué no cambia

- **El sobre de Exa y su tope diario deciden igual:** con el sobre gastado no hay búsqueda.
- **La política de fuentes es la misma:** cada hecho lleva su fuente, fecha y estado, y la crónica cita hechos, nunca texto de un medio.
- **El coste es mínimo:** en temporada hay un partido de la Primera A al día. Con la víspera y las dos pasadas son unas 5 o 6 búsquedas por partido: unos US$ 0,09 por partido al precio con el que el libro cuenta cada búsqueda.
- Ningún pick, probabilidad, umbral ni texto cambia por esto. Solo cambia qué se busca.

## Comprobado

- **En local:** pruebas de la cobertura (las dos pasadas de Colombia con el orden encendido, ninguna con el orden apagado, el resto del grupo 4 con sus topes, y el interruptor de cobertura manda) y de la víspera (Colombia con mercado entra con el orden encendido y el grupo 1 queda como estaba). `ruff` y `mypy`, limpios.
- **En producción, en solo lectura:**
  - El registro de búsquedas de los 22 partidos de la Primera A del 24-nov al 16-dic: 0 búsquedas y 0 hechos de la web.
  - La simulación de 7 días del orden (`scripts/ia_research_order --days 7 --slots 20`, 15-dic): 582 partidos; nivel A 66 (los buscaría todos), B 201 (74), C 48 y D 267. Ningún partido de nivel A queda fuera, que es el criterio del plan para encenderlo.

## Encendido

El orden de investigación (D1) está aprobado desde el 27-nov, con aviso antes de encenderlo. Se enciende con el kit de interruptores en una ventana anunciada, y se vuelve atrás con el mismo kit. Este cambio llega a producción apagado y solo actúa desde esa ventana.
