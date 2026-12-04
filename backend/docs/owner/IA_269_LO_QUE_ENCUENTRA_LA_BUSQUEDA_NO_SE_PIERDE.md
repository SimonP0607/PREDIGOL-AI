# IA-269 · Lo que encuentra la búsqueda de un partido no se pierde

*Plan de ejecución de la segunda auditoría, requisitos C-14 y C-15 (primera parte). 4-dic-2026.*

## Qué pasaba (medido en producción, 4-dic)

La búsqueda de víspera del Bayern–Paderborn (3-dic 17:22 UTC) pagó dos búsquedas y devolvió 16 resultados pertinentes: alineaciones probables de bundesliga.com, la rueda de prensa de Kompany, BR y Sportschau sobre Urbig y Upamecano, la previa del Paderborn en WDR, Merkur. La extracción respondió con 3.416 tokens: más de 20 elementos, y el esquema (`Extracted`, máximo 20) **rechazó la respuesta entera**. Resultado: 0 piezas, y la pestaña dijo «no encontramos noticias relevantes». En 7 días, 67 de 1.862 extracciones respondieron con más de 2.400 tokens: son las de los partidos con muchas bajas, es decir, los grandes.

Además, ningún resultado de búsqueda llegaba al banco de noticias (`news.items`): 0 con origen «búsqueda».

## Qué cambia

1. **Cada elemento se comprueba por separado** (`fbi.ai.collectors.parse_items`): uno fuera del esquema se descarta y se cuenta (`dropped_items`); los demás se guardan, hasta 40. La petición no cambia (`extract-v1`, mismo límite de 4.000 tokens: la respuesta del Bayern cupo, 3.416; lo que fallaba era el esquema), así la batería adversarial sigue preguntando byte a byte lo mismo.
2. **La búsqueda alimenta el banco** (`fbi.news.search_bank`, `search-bank-v1`): cada resultado se ofrece a `news.items` con `found_via = search` y, si se guarda, se enlaza al partido y a sus dos equipos (`mencionado`, método `plantilla`). Decide la política de fuentes (IA-063): una fuente que no permite guardar nada queda `refused`. El título es metadato privado; el texto de la página no se guarda. Lo hace el pase de noticias (`fbi.news.pipeline`, cada 30 minutos, `FBI_NEWS_STORIES=shadow`), que lee las búsquedas pagadas de las últimas 6 horas del libro de gastos (`ai.usage`) y su respuesta ya filtrada por la política en la caché (`ai.research_cache`), y en ese mismo pase las agrupa y clasifica como cualquier artículo. La búsqueda no se toca y `fbi.ai` no importa el paquete de noticias (el ciclo de importaciones no crece). El informe del pase dice `banked` por resultado.

## Interruptor

`FBI_NEWS_SEARCH_BANK`: `off` de nacimiento; `shadow` escribe en el banco. No publica nada: `FBI_NEWS_V2` sigue apagado por su puerta legal.

## Lo que no cambia

Ninguna probabilidad, pick ni pantalla. El coste no sube: no hay búsquedas ni llamadas nuevas.

## Vuelta atrás

`FBI_NEWS_SEARCH_BANK=off` con el kit; revertir el commit para la extracción.
