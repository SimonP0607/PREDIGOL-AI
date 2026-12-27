# IA-586 · La cuenta apunta lo que Exa cobra

**Estado (27-dic-2026): en curso. Sin interruptor ni migración.**

Decisión del dueño del 26-dic-2026: «Sí, hazlo», a que nuestra cuenta apunte lo que Exa dice que cobró en cada búsqueda.

## Qué se encontró

| Del 1 al 26 de diciembre | US$ |
|---|---|
| Lo que dice el panel de Exa del dueño | 28,62 (27,37 en 3.900 búsquedas; 1,04 en contenidos; 0,21 en el agente) |
| Lo que decía nuestra cuenta | 47,27 |

Una búsqueda cuesta US$0,007. La cuenta apuntaba cada una al precio de lista con que se presupuestó en octubre, US$0,015.

## Qué cambia

- Cada búsqueda se apunta con lo que Exa dice en su respuesta (`costDollars.total`). El precio de lista solo se usa si la respuesta no lo dice, y ahora es US$0,007.
- El sobre sigue en US$100 al mes y las reglas de corte no cambian. Como cada búsqueda cuenta la mitad, el sobre alcanza para el doble.
- El mensaje de la mañana y el panel de costes enseñan la cifra nueva.
- Lo ya apuntado en diciembre no se reescribe: el libro solo se añade. La diferencia de este mes se verá en el panel hasta el 31.

## Dónde está

`src/fbi/ai/collectors.py` (`charged`, `default_search`), `src/fbi/analyst/search.py` (`Priced`), `src/fbi/ai/entity_research.py`, `src/fbi/ai/pricing.py`. Pruebas: `tests/unit/test_exa_charged_ia586.py`.
