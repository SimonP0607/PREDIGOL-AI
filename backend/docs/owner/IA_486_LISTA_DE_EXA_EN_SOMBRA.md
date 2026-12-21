# IA-486 · La lista de bajas que escribe Exa, medida en sombra con partidos reales

*Intelligence, 21-dic-2026. Idea del dueño del 18-dic: que Exa entregue ya la lista y no haya que leer las páginas.*

## De dónde viene

En la prueba del 18-dic con 30 partidos ya jugados, la forma que más bajas ciertas encontró fue una búsqueda profunda en la que Exa escribe la lista él mismo: 173 contra 116 de la búsqueda de ese día, y 1 partido de 30 sin ninguna contra 9. No se encendió porque esa prueba era con partidos pasados y porque una noticia que llega al lector necesita su fuente, su fecha y pasar las pruebas de seguridad del extractor.

## Qué hace ahora

Con el interruptor en sombra, la búsqueda de antes del partido de un partido de nivel A pide además esa lista a Exa, una vez por partido, y la guarda con las fuentes que Exa da para cada baja.

- **Nada la lee.** No entra en noticias, crónicas, picks ni páginas. Solo se guarda para medirla.
- **Coste:** una búsqueda profunda por partido, unos US$ 0,012, del sobre de Exa y respetando la reserva de las competiciones prioritarias.
- **Si Exa falla,** se anota y la pasada sigue.

## Cómo se mide

`python -m scripts.ia_exa_list report` compara, en cada partido ya jugado con convocatoria confirmada:

| | La lista de Exa | Lo que extrae hoy el sistema |
|---|---|---|
| Bajas ciertas (no estaban en la convocatoria) | se cuenta | se cuenta |
| Dadas por baja y fueron titulares | se cuenta | se cuenta |
| Dadas por baja y fueron al banquillo | se cuenta | se cuenta |
| Nombres que la plantilla no conoce | se cuenta | se cuenta |

Además cuenta cuántas bajas de la lista traen fuente.

## Qué decide la medida

Con una o dos semanas de partidos se verá si la lista encuentra más que el sistema de hoy sin dar por baja a más titulares, y si trae fuente en cada baja. Solo entonces se plantea que alimente las noticias, con su propio trabajo de fuentes y seguridad.

## Despliegue

Sin migración. Interruptor `FBI_EXA_LIST`: ausente o cualquier otra palabra, apagado; `shadow`, guarda la lista. Solo lo lee el worker.
