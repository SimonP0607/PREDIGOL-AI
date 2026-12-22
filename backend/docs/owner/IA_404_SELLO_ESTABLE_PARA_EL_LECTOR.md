# IA-404 · El sello estable para el lector (1X2 y más/menos 2,5), detrás de un interruptor

*Intelligence, 16-dic-2026. Orden del dueño del 16-dic: «TODO DEBE ESTAR CALIBRADO … HAY QUE ARREGLARLO CON URGENCIA».*

## Qué cambia cuando se enciende

Con `FBI_FORECAST_SEAL_READERS=1`, en 1X2 y en más/menos 2,5 el lector ve la cifra del sello estable en un caso concreto: cuando la de `forecast-v1` no está calibrada porque su precio tiene más de 6 horas y la del sello sí lo está.

La cifra del sello sale de los mismos números del modelo y del mismo calibrador campeón; solo cambia el precio, que es el más reciente de los últimos 4 días.

- Se toma el mercado entero, con todos sus resultados de una misma lectura. Nunca se mezclan dos lecturas.
- Ambos marcan no entra, porque no pasó AD-B03 v2 y sigue con la regla de 6 horas.
- Nada sin calibrar llega al lector (IA-394).
- Vale para la página del partido y para las listas: el resultado probable de Inicio y de la lista de partidos. Todo lo que lee el pronóstico como lo ve el lector pasa por `fbi.api.services.forecast`.

## Por qué

En los 86 partidos de las próximas 48 h (16-dic, 01:20 UTC), el 1X2 estaba calibrado en 56 con `forecast-v1` y en 76 con el sello estable. AD-B03 v2 (IA-403) midió esa cifra en 2.802 partidos (1X2) y 2.692 (más/menos):

- **Frente al modelo sin calibrar:** baja su log loss en 0,023.
- **Calibración:** ECE de 0,021 o menos.
- **Frente al precio que usa:** queda 0,0018 y 0,0012 por encima (el límite es 0,002).

## Cuándo se enciende

Solo cuando firmes el veredicto PASA de AD-B03 v2 para estos dos mercados. El interruptor nace apagado: con él apagado, todo sigue exactamente como ahora.

Seguridad tiene que añadir `FBI_FORECAST_SEAL_READERS` al kit de interruptores. Después lo enciende Intelligence en una ventana y lo comprueba a 1, 10, 30 y 60 minutos. Para volver atrás basta con apagarlo y reiniciar la API.

## Despliegue

Sin migración. Interruptor nuevo apagado: `deploy/vps/app.env.example` y `docs/owner/INTERRUPTORES_UX.md`.
