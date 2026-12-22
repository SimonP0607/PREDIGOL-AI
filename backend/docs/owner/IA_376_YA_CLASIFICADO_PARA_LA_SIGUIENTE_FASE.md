# IA-376 · «Ya está clasificado para la siguiente fase»: lo escribe el código cuando está demostrado

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

El 16-dic se juega la última jornada de la fase liga de la Champions femenina y el 17-dic la de la Conference League. Con una jornada por delante, 8 de los 18 equipos de la Champions femenina y 18 de los 36 de la Conference League ya no pueden quedar fuera de los puestos de la siguiente fase. La crónica solo decía dónde están: «Brighton es 5.º, en zona de clasificación a la siguiente fase».

No lo decía por dos razones:

- la zona viene en escalones con las mismas palabras: en la Conference League, del 1.º al 8.º van a octavos y del 9.º al 24.º a la eliminatoria previa;
- un equipo cuyo puesto dentro de esos escalones todavía puede cambiar no tiene «nada en juego», y por eso IA-352 no le dice «ya no puede salir de ella».

Es lo que el plan llama «escenarios probados en la crónica» (frente 2, punto 2.3) y lo que PM pidió como «la importancia del partido» (PM-05-08).

## Qué hace ahora

- **El paquete lo demuestra** (`fbi.ai.context.next_phase_secured`). Se calcula el peor caso del equipo: pierde todo lo que le queda. Se cuentan arriba de él todos los demás que puedan acabar con sus mismos puntos o más:
  - cada partido que le queda a cada uno cuenta como victoria, también cuando juegan entre ellos;
  - un empate a puntos cuenta en contra, así que no hace falta ningún criterio de desempate.
  - Si aun así el equipo no puede caer por debajo del último puesto de la zona, ya está clasificado.
- **Solo se dice cuando la tabla y el calendario cuadran.** Para cada equipo de la tabla, los partidos jugados más los que le quedan tienen que dar su calendario entero de la fase. Si la tabla va un partido por detrás de los resultados, o falta un partido en el calendario, no se dice nada.
- **Además tienen que cumplirse estas condiciones:**
  - el calendario tiene que ser el de la fase entera (IA-347);
  - la tabla tiene que contar tres puntos por victoria;
  - la zona tiene que ser la de la siguiente fase del propio torneo (IA-368), empezar en el primer puesto y dejar a alguien fuera;
  - la temporada tiene que estar revisada contra su reglamento (IA-375).
- **La frase la escribe el código** después de la tabla y del «último partido» (IA-372):
  - «Juventus W ya está clasificado para la siguiente fase del torneo.»
  - Si los dos lo están, una sola frase: «Bayern Munich W y Barcelona W ya están clasificados para la siguiente fase del torneo.»
  - En inglés: «… has already qualified for the next phase of the competition.»
  - Usa las mismas palabras que «pelea por un puesto en la siguiente fase del torneo». Nunca «asegurado» ni «sure»: un hecho demostrado se cuenta como lo que es, sin palabras de certeza, que el lector nunca lee.
- **Ningún modelo recibe el dato:** ni el de la crónica, ni el revisor de picks, ni el brief. El bloque `table_secured` del paquete solo lo lee el código (`fbi.ai.views.CODE_BLOCKS`), igual que el de IA-354.
- **No se repite lo que la tabla ya dice:** si al equipo ya no le queda nada en juego, la frase de tabla dice «y ya no puede salir de ella».
- **No hay ningún hecho nuevo en la lectura** que consume la web. UX no tiene que cambiar nada.
- **No se paga ninguna llamada nueva.** La crónica ya escrita de un partido se conserva sin modelo y el código añade la frase (IA-353).

## Comprobado

- **En local:**
  - 28 pruebas unitarias. Cubren los seis puestos de una fase de seis; el empate en contra; los partidos que le quedan a cada uno, también uno aplazado; una tabla que va un partido por detrás; un equipo sin partidos en el calendario; una tabla mal ordenada; una zona por encima; una liga cuyas plazas son de otro tipo; la frase en los dos idiomas, una para los dos equipos y «e» delante de un nombre que suena «i»; y su lugar en la entradilla.
  - La frase pasa todos los controles de una frase escrita por un modelo y ninguna palabra de certeza.
  - 3 pruebas de integración con una base real:
    - el bloque, sus fuentes y que no lo recibe ningún modelo (la huella del revisor no cambia);
    - una tabla que va un partido por detrás y un calendario que no se sabe entero no dicen nada;
    - la crónica ya escrita se conserva sin llamar al modelo, con la frase al final de la entradilla, y la lectura no gana ningún hecho.
- **Medido en producción** el 14-dic a las 04:05 UTC, en solo lectura, con el código de la rama y `FBI_CONTEXT_PLACES=on`, sobre 227 partidos de los cinco días siguientes:
  - 184 partidos tienen tabla; 47 equipos están en puestos de la siguiente fase.
  - 26 equipos, de 20 partidos, ya están clasificados: los 8 de la Champions femenina y los 18 de la Conference League.
  - Las 26 frases se volvieron a contar con otro código, que parte de la tabla y de los partidos que le quedan a cada equipo en la base de datos. Las 26 dan «ok»: el peor puesto de cada uno está dentro de la zona.
  - Leí las tablas a mano. Por ejemplo, el Arsenal W (8.º, 8 puntos) puede acabar como mucho 12.º, el último puesto de la zona: Roma (10), Benfica (9), PSG y Paris FC (8, empatados) son los únicos que pueden alcanzarle. El Gent (18.º, 8 puntos) puede acabar como mucho 24.º.
  - Las crónicas de lectores de 14 días no contienen ninguna frase de un modelo que diga que un equipo ya está clasificado. La frase solo la escribirá el código.

## Riesgo y vuelta atrás

- La afirmación es fuerte («ya está clasificado») y por eso solo se dice demostrada. Cuenta como victoria cada partido que le queda a cada rival, incluso entre ellos, y los empates en contra. Exige que tabla y calendario cuadren para cada equipo.
- Si la tabla está atrasada o el calendario incompleto, no dice nada.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.

## Anotado para después

Un modelo podría escribir por su cuenta «ya está clasificado» o «necesita ganar para clasificarse»: los controles de tabla no leen esas palabras. En 14 días de crónicas de lectores no ha pasado ni una vez, porque el modelo no recibe la tabla. Si llega a pasar, se mide con una repetición de 7 días antes de añadir el control. No basta con prohibir las palabras: «el perdedor queda eliminado» de una eliminatoria es cierto y aparece a menudo.
