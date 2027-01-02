# IA-725 · Mi parlay suma la cifra que la página escribe al lado de cada cuota

**Estado: en producción desde el 2-ene-2027, 3:49 a. m. Sin migración ni interruptor. Lo nota cualquier lector que arme su parlay.**

## Qué pasaba

Mercados escribe al lado de cada cuota la probabilidad de PrediGol (IA-571). Al llevar esa misma cuota a «Mi parlay», el total «según PrediGol» no la usaba: en los cinco mercados tomaba la del método de antes, y en los demás, la de las casas.

Medido en producción el 2-ene-2027, con 40 partidos de las 48 horas siguientes y las 2.501 cuotas que tenían las dos cifras:

| Cuotas | Cuántas | Se separaban de media | 3 puntos o más | 10 puntos o más |
|---|---|---|---|---|
| Resultado, goles, ambos marcan, hándicap y doble oportunidad | 1.211 | 6,3 puntos | 60 % | 23 % |
| Los demás mercados | 1.290 | 1,7 puntos | 13 % | 2 % |

El caso más claro: más de 2,5 goles a cuota 1,35. La página decía 74 %, las casas 73 % y Mi parlay sumaba 45 %. Con dos selecciones así, «de cada 100 parlays así acertarían unos 20» donde la página lleva a 55.

## Qué cambia

- **Mi parlay pide la cifra de la página**, selección por selección: lo que el pronóstico del partido dice y, para lo demás, la línea medida. Es la misma lectura que arma Mercados (`market_probs.beside`), no una copia.
- **Donde la página no escribe ninguna, se usan las casas**, como antes, y se sigue diciendo.
- **«¿Por qué baja la probabilidad de mi parlay?»** cuenta con las mismas cifras, porque lee la misma cuenta.
- **Los parlays que alguien ya guardó no cambian.** Guardan lo que se dijo al armarlos.

Lo que no cambia: las reglas de Mi parlay (una selección por partido, hasta diez), la cuenta de las casas, lo que deja a la larga y los avisos.

## Cómo se comprueba

- `tests/integration/test_mi_parlay_says_the_page_ia725.py` compara las dos cifras en todos los precios de un partido: si algún día se separan, la revisión no pasa.
- Con el código de esta rama y los datos de producción (solo lectura, 2-ene-2027): 1.403 cuotas de 23 partidos, ninguna distinta.
