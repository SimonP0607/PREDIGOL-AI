# IA-409 · Más/menos 2,5 y ambos marcan sin cuota, para el lector

*Intelligence, 16-dic-2026. Sigue a IA-407 (AD-B11) e IA-408 (el calibrador en sombra).*

## Qué cambia con el interruptor encendido

Cuando un partido no tiene ningún precio en los últimos 4 días, su cifra de más/menos 2,5 y de ambos marcan queda sin calibrar y el lector no la ve. Con `FBI_FORECAST_NOMARKET_READERS` encendido, en esos dos mercados el lector ve la cifra del modelo corregida por el calibrador con todos los resultados (`outcome-cal-v1`). Ese calibrador pasó AD-B11 el 16-dic.

- **Condición.** Solo si firmaste CAMPEÓN el calibrador de ese mercado (IA-408, `scripts/ia_outcome_cal_fit.py sign`). Se usa el ajuste más reciente conocido en ese momento.
- **Sin intervalo.** La web dice «sin rango medido». El intervalo del modelo no se traslada a la cifra corregida.
- **Etiqueta.** La de siempre para una cifra calibrada («Calibrada»), con la frase de base `champion`: «PrediGol corrigió la probabilidad del modelo con partidos ya jugados». Es cierta para este calibrador. No cambia el contrato de la API.
- **Lo que no toca.** El 1X2 no cambia: no pasó AD-B11 y se mide en AD-B12. Ambos marcan con un precio viejo tampoco: se mide en AD-B13. Nunca llega al lector una cifra sin calibrar.

## Interruptor

`FBI_FORECAST_NOMARKET_READERS`, apagado de serie. Lo enciende Intelligence con el kit de Seguridad, después de tu firma de AD-B11 y con la aceptación de UX. Está en `app.env.example`, en `INTERRUPTORES_UX.md` y en el mapa de la capa de usuario.

## Despliegue

Sin migración (las tablas son de IA-408). Apagado no cambia nada.
