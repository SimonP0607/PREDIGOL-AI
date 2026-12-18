# IA-479 · Córners, tarjetas, amarillas y mitades para el lector

*Intelligence, 18-dic-2026. Contrato acordado con UX en `claude/CONTRATO_CORNERS_TARJETAS_PARA_UX_20261216.md` (secciones 2 y 6). Orden del dueño del 16-dic: «TODO DEBE ESTAR CALIBRADO».*

## Qué hace

Con `FBI_FAMILY_READERS` encendido, el pronóstico de un partido lleva para el lector la sección `families`. Solo trae las líneas que el dueño firmó el 17-dic, cada una con su cifra calibrada.

| Mercado | Líneas | Cómo se calibra | `basis` |
|---|---|---|---|
| Córners de cada equipo | 3,5 a 6,5 | calibrador de conteos firmado (AD-B07) | `champion` |
| Tarjetas totales | 3,5 a 5,5 | calibrador de conteos firmado | `champion` |
| Tarjetas de cada equipo | 1,5 y 2,5 | calibrador de conteos firmado | `champion` |
| Córners totales | 9,5 | calibrador con todos los resultados (AD-B14) | `champion` |
| Amarillas del visitante | 2,5 | calibrador con todos los resultados (AD-B14) | `champion` |
| Mitad con más goles, del partido y del visitante | — | calibrador con todos los resultados (AD-B11) | `champion` |
| Córners totales | 12,5 | cifra del modelo, comprobada sin corrección (AD-B14) | `verified` |
| Córners «quién tiene más» | — | comprobada sin corrección | `verified` |
| Amarillas totales | 2,5 | comprobada sin corrección | `verified` |
| Amarillas del local | 1,5 y 2,5 | comprobada sin corrección | `verified` |
| Amarillas del visitante | 1,5 | comprobada sin corrección | `verified` |

## Qué no llega al lector

- Ninguna línea fuera de esa tabla, ni una cuyo calibrador no esté firmado ese día.
- El nombre del modelo, la cuota justa y el intervalo.
- Ninguna cifra sin calibrar.

## Por qué líneas concretas y no todas

El modelo calcula todas las líneas. La calibración se comprueba línea por línea, y solo pasaron estas. Una línea nueva entra con su propia prueba superada y la firma del dueño.

## Contrato

Aditivo. `basis` admite el valor nuevo `verified`. Cada línea lleva su `basis` y su `calibration`. Cada mercado lleva `side` (`home`, `away` o nulo) y `model` pasa a ser opcional. Los tipos de la web van en el mismo PR; la web no pinta nada nuevo hasta el diseño de UX.

## Interruptor

`FBI_FAMILY_READERS`, apagado de serie. Apagado, la respuesta de la API no cambia. Solo lo enciende el dueño, después del PR de diseño de UX, con el kit y en una ventana anunciada.

## Pruebas

`tests/unit/test_family_readers_ia479.py` y `tests/integration/test_family_readers_ia479.py`.
