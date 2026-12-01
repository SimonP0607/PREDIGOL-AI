# IA-243 · Auditoría de los estados de liquidación y de la dependencia en los parlays en sombra (RP-11.2)

Qué es: la auditoría que el plan pide para cerrar RP-11.2. El cálculo de la conjunta sobre los seis estados de liquidación de cada pata
(ganada, media ganada, devuelta, anulada, media perdida y perdida) y la marca de dependencia de cada par existían desde IA-211, pero **nadie
los había corrido nunca sobre un parlay guardado**. Esta pieza los corre sobre los parlays que `parlay-v6` guarda en sombra y dice qué
encuentra.

Qué no es: no construye ningún parlay, no cambia ninguna probabilidad y nunca sube una. No es la prueba 7 de coherencia de las líneas del
pronóstico: esa mira la cifra única, no un parlay, y depende de RP-2.2.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no
cambia nada: solo lee.

## Dos cosas que encontré al leer el código antes de construir nada

1. **En los parlays en sombra los seis estados se quedan en dos.** La regla de `parlay-v6` solo admite patas que no pueden devolver ni partir
   la apuesta (1X2, doble oportunidad, ambos marcan y medias líneas de totales y de hándicap). Así que cada pata gana o pierde. El valor de
   los seis estados llegará cuando un constructor admita líneas enteras o de cuarto, no antes. La auditoría no lo da por hecho: vuelve a
   preguntar por cada pata guardada, y si alguna pudiera devolver lo dice.
2. **`parlay-v6` admite dos patas de un mismo partido, y la puerta de parlays exige partidos distintos.** Las dos reglas están en el código y
   no coinciden. Un parlay en sombra con dos patas del mismo partido no podría pasar la puerta por su estructura. La auditoría dice cuántos
   hay. **No toco ninguna de las dos reglas:** cuál manda es una decisión de producto que conviene tomar con esa cifra delante.

## Qué dice la auditoría

Para los parlays construidos en la ventana (treinta días de producto, el cierre de la ficha):

- **El criterio de la ficha:** «los estados suman uno en todos los parlays en sombra». Con ningún parlay dice «sin dato», nunca «se cumple».
  Y **no se cumple** si a algún parlay no se le puede dar su distribución, por cualquiera de los dos motivos de abajo.
- **Parlays sin distribución porque una pata podría devolver o partirse.** La probabilidad de devolución no se guardó y no se inventa: se
  cuentan y se listan.
- **Parlays sin distribución porque tienen dos patas del mismo partido.** El cálculo de estados nunca combina dos patas de un partido. Se
  cuentan y se listan.
- **El producto guardado frente al de las patas**, dentro de lo que permite el redondeo de lo guardado.
- **Las marcas de dependencia de cada par**, con la correlación medida entre partidos de una misma competición y día. Solo marca donde hay
  medida: victoria local, empate, victoria visitante, más de 2,5 goles y ambos marcan; el resto queda «sin medida».
- **La dependencia que usó `parlay-v6` en cada par**, por su fuente, tal como la guardó.
- **Pares del mismo partido con patas de familias distintas.** Son los únicos que cubre la tabla de EXP-E7 (goles, córneres y tarjetas de un
  mismo partido). Como `parlay-v6` solo toma patas de la familia de goles, lo esperado es cero; se cuenta de lo guardado, no se supone.

## Cómo se lee

```
python -m scripts.ia_parlays_v6 states [--days 30] [--to 2026-12-30] [--text]
```

Con `--text` lo dice en palabras; sin él, en JSON como las demás órdenes de ese comando. Abre la base en modo de solo lectura.

## Límites que conviene saber

1. La tabla de EXP-E7 no se usa todavía para marcar nada, porque ningún parlay en sombra puede tener un par de los que mide. Se usará cuando
   exista un constructor que mezcle familias dentro de un partido; hoy esa combinación está prohibida.
2. El día y la competición de cada pata son los que se guardaron con ella. Si un partido cambió de fecha después, la auditoría mira lo que el
   parlay supuso al construirse.
3. La anulación de una pata no tiene probabilidad en ningún sitio: es un estado que puede ocurrir, pero el cálculo le da peso cero.
4. Una marca no corrige la conjunta: dice dónde puede estar equivocada.
5. No hay cifras de producción.

## Lo que sigue en RP-11.2

Correr la auditoría en producción (es el cierre de la ficha) y llevar a cero las violaciones de la prueba 7 de coherencia, que hoy dependen
de RP-2.2. RP-11.2 sigue **parcial**.

## Pruebas

- `tests/unit/test_parlay_states_audit.py` (13): la regla que se vuelve a preguntar es la de `parlay-v6`, leída de su código, y la puerta
  exige partidos distintos; el módulo no importa la regla de la sombra y solo lee; un parlay de líneas sin devolución suma uno; una pata que
  podría devolver o partirse deja al parlay sin distribución; dos patas de un partido; el producto guardado y su tolerancia; las marcas de
  cada par y dónde hay medida; la dependencia guardada por fuente; patas que faltan y «sin dato»; una distribución que no suma se detecta; el
  informe y sus recortes.
- `tests/integration/test_parlay_states_audit.py` (5), con base de datos real: doce parlays escritos en las tablas de la sombra, de los que
  ocho entran en la ventana, con cada caso; patas guardadas en días distintos; dos partidos del mismo día en competiciones distintas; una
  transacción de solo lectura que no cambia ni una fila; la orden de punta a punta, con su conexión de solo lectura.
- 46 mutaciones del código, una a una. En la primera vuelta las pruebas detectaban 43: sobrevivían tres (agrupar las patas solo por el día
  y no por la competición; no decir en palabras los parlays con patas de menos; y que `--to` no llegara a la lectura, que no se veía porque
  la fecha de la prueba coincidía con la de hoy). Tienen ahora su prueba. Detectan las 46.
