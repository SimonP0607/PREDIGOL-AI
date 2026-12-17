# IA-476 · El lector ya no recibe el intervalo de una cifra calibrada

*Intelligence, 17-dic-2026. Responde a la pregunta de UX del 17-dic a las 20:05 UTC (`claude/RESPUESTA_UX_A_INTELLIGENCE_CONTRATOS_20261215.md`, punto 10).*

## Qué vio UX

Con el sello estable encendido, el 1X2 llegaba al lector con un intervalo de menos de un punto, por ejemplo «entre 56,2 % y 56,5 %». En 94 de los 95 partidos del 18 y el 19-dic con 1X2, los dos extremos daban el mismo número entero. La web escribía «sin rango medido», que no era exacto porque el rango venía.

## Qué mide ese intervalo

Es el intervalo del propio modelo pasado por el calibrador con el mismo precio. Dice cuánto se mueve la cifra calibrada cuando se mueve la del modelo, con el precio quieto. No incluye lo que no sabe el calibrador ni lo que se mueve el precio. Con un calibrador que se apoya mucho en el mercado, como el del 1X2, se queda en décimas. Por eso no es la incertidumbre de la cifra que lee el lector, y en ningún mercado lo es: en más/menos sale más ancho, pero es el mismo cálculo.

## Qué cambia

- **El lector:** el pronóstico llega sin intervalo (`low` y `high` nulos) en todos los mercados. La web ya dice «sin rango medido», y ahora es cierto.
- **La vista previa de la consola:** conserva el intervalo guardado, junto a la cifra del modelo.
- Las cifras no cambian, ni lo que se guarda, ni ningún interruptor.

## Lo que queda

Un intervalo de verdad para el lector tendría que medir la incertidumbre del calibrador y la del precio. Si se hace, irá medido y en su propio PR. El bloque de probabilidad por cuota (C-14) usa el mismo intervalo guardado, redondeado a puntos enteros; se le pregunta a UX si quiere el mismo trato.

## Despliegue

Sin migración ni interruptor. El cambio llega al lector con el despliegue.
