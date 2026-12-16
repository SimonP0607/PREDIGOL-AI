# IA-403 · Sello estable v2: medir la cifra que ve el lector en los días antes del partido

*Intelligence, 16-dic-2026. Orden del dueño del 16-dic: «ESTO ES CRÍTICO Y HAY QUE ARREGLARLO CON URGENCIA, TODO DEBE ESTAR CALIBRADO».*

## Qué pasa hoy

Para el lector, la cifra del 1X2, de más/menos 2,5 y de ambos marcan sale de `forecast-v1`. Solo se da por calibrada si el precio del mercado tiene 6 horas o menos. Si no, queda sin calibrar y, desde IA-394, el lector no la ve.

El precio se captura pocas veces al día. Por eso, en los días previos al partido, muchas cifras pasan de calibradas a sin calibrar solo porque el precio envejeció. El modelo y el calibrador son los mismos.

| Lectura del 16-dic, 01:20 UTC (partidos de las próximas 48 h) | Partidos con pronóstico | Con 1X2 calibrado |
|---|---|---|
| `forecast-v1` (lo que ve el lector) | 86 | 56 (65 %) |
| sello estable `forecast-v1-seal` (en sombra) | 86 | 76 (88 %) |

Los 10 que siguen sin calibrar con el sello no tienen ningún precio todavía.

## Por qué hace falta una v2

El sello estable acepta el precio más reciente de los últimos 4 días. Desde el 16-nov se escribe en sombra, y su protocolo AD-B03 v1 tenía que decir si esa cifra con un precio viejo sigue siendo buena.

La v1 puntúa solo la última lectura antes del saque, y esa casi siempre lleva un precio fresco. Del 17-nov al 15-dic, en el 1X2 solo 28 de 2.974 tenían un precio de 6 a 24 horas, y ninguna de 24 a 96. Nunca llegaría a su muestra de 1.500, y además no mide lo que ve el lector en los días previos.

## Qué mide la v2 (`proto-ad-b03-v2`)

- **Qué se mira.** La cifra del sello vigente 12, 24 y 48 horas antes del saque, cuando su precio tenía más de 6 horas. Un partido y mercado cuenta una sola vez, en el momento más cercano al saque que cumpla.
- **Pasa si se cumplen las tres:**
  1. baja el log loss del modelo sin calibrar (el límite superior del intervalo, remuestreando días, es menor que 0);
  2. cada resultado tiene un ECE de 0,03 o menos;
  3. no es peor que el precio que usó en más de 0,002.
- **Muestra mínima:** 1.500 partidos en 5 días por mercado. Contada sin mirar ningún resultado, hay unos 2.700 partidos por mercado.
- **Qué permite un PASA.** No enciende nada. Con un PASA en un mercado, puedes firmar que el lector vea en ese mercado la cifra del sello estable. Ese cambio irá en su propio PR.
- **La v1 se conserva** tal como se registró. La v2 la sustituye en el catálogo de firmas (`IA_143_FIRMA_DE_PROTOCOLOS.md`).

## Orden de medición

`python -m scripts.ia_seal_b03`: solo lectura; da el veredicto por mercado.

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
