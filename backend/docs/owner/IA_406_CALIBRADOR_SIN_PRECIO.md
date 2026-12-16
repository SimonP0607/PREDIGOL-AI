# IA-406 · Cifras sin ningún precio: el calibrador del modelo solo

*Intelligence, 16-dic-2026. Orden del dueño del 16-dic: «ESTO ES CRÍTICO Y HAY QUE ARREGLARLO CON URGENCIA, TODO DEBE ESTAR CALIBRADO».*

## Qué falta después de IA-403 e IA-404

El sello estable (IA-403, IA-404) calibra con un precio de hasta 4 días. Quedan sin calibrar los partidos que no tienen **ningún** precio en esos 4 días. Pasa sobre todo de 3 a 4 días antes del partido, cuando las casas todavía no han abierto el mercado, y en ligas que casi no cotizan.

El campeón de cada mercado (`logit2`) mezcla la cifra del modelo con la del mercado. Sin mercado no se puede aplicar. Hoy esas cifras salen sin calibrar y, desde IA-394, el lector no las ve.

Contadas sin mirar ningún resultado, del 17-nov al 15-dic hubo unos 2.700 partidos por mercado con una lectura sin precio entre 12 y 96 horas antes del saque.

## La idea

`cal-logit2-v1` ajusta cada día, para cada mercado y modelo, tres calibradores con la misma validación walk-forward: `identity`, `platt` y `logit2`. El `platt` corrige la cifra del modelo sola (z = a + b·logit(p)) y no necesita precio. Hasta hoy nadie lo usaba, porque el campeón es `logit2`.

## Qué mide AD-B10 (`proto-ad-b10-v1`)

- **Qué se mira.** La lectura del sello vigente 12, 24, 48, 72 o 96 horas antes del saque, cuando estaba sin calibrar por falta de precio (`needs_price`). Se le aplica el `platt` más reciente de su mercado y modelo que ya existía en ese momento, resultado por resultado, y se escala para que sume uno. Así lo aplica `forecast-v1`. Un partido y mercado cuenta una vez, en el momento más cercano al saque que cumpla.
- **Pasa si se cumplen las dos:**
  1. baja el log loss del modelo sin calibrar (el límite superior del intervalo, remuestreando días, es menor que 0);
  2. cada resultado tiene un ECE de 0,03 o menos.
- **Sin mercado no hay comparación con el mercado.** Esa condición de la puerta de calibración no aplica. Se informa aparte cuánto se pierde frente al precio del saque en los partidos que sí lo tuvieron.
- **Muestra mínima:** 1.500 partidos en 5 días por mercado.
- **También informa** por momento, por modelo y por tramo de liga. Da además la cobertura de las próximas 96 horas: cuántas cifras están calibradas hoy y cuántas sin precio cubriría el `platt`.
- **Qué permite un PASA.** No enciende nada. Con un PASA en un mercado, puedes firmar que el lector vea ahí la cifra «calibrada sin mercado» cuando no haya precio. Ese cambio irá en su propio PR, con su interruptor apagado y la aceptación de UX para la etiqueta.

## Resultado de la medición (16-dic, 02:53 UTC)

Una sola evaluación, hecha después de subir el protocolo (02:47 UTC), con partidos del 17-nov al 15-dic:

| Mercado | Veredicto | Partidos (días) | Platt menos modelo sin calibrar (IC 95 %) | ECE con platt (sin calibrar) | Frente al precio del saque (informativo) |
|---|---|---|---|---|---|
| 1X2 | NO PASA | 2.764 (29) | +0,0001 (−0,0024; +0,0026) | 0,024 (0,019) | +0,027 |
| Más/menos 2,5 | NO PASA | 2.649 (29) | +0,0018 (−0,0000; +0,0036) | 0,062 (0,055) | +0,030 |
| Ambos marcan | NO PASA | 2.676 (29) | −0,0041 (−0,0078; −0,0002) | 0,045 (0,048) | +0,010 |

El `platt` de `cal-logit2-v1` se ajusta con las selecciones que marcó la capa de decisión, no con todos los resultados de todos los partidos, y no sirve para estas cifras. Siguen ocultas al lector y ningún calibrador cambia de rol. Cobertura de las próximas 96 horas al medir: de 398 partidos con 1X2, 17 calibrados hoy y 278 sin ningún precio.

## Orden de medición

`python -m scripts.ia_noprice_b10`: solo lectura; da el veredicto por mercado y la cobertura.

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
