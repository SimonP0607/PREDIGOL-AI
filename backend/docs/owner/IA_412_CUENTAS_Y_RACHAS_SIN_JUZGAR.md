# IA-412 e IA-413 · Cuentas y rachas que ningún control leía, y frases que quedan sueltas

*Intelligence, 16-dic-2026. Sale de la muestra v4 del laboratorio del 16-dic, leída a mano (`claude/MUESTRA_CRONICA_V4_LAB_20261216.md`). Los controles son los mismos para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

La muestra tenía frases falsas que pasaban todos los controles:

- «Al-Fateh no ha ganado en casa en los últimos cinco», con un registro en casa de una victoria en cinco partidos.
- «tras no ganar como local en sus últimos cinco encuentros» (Lecce).
- «Häcken W no ha ganado en sus últimos partidos», cuando su último partido fue una victoria.
- «Watkins, que ha marcado en cada uno de sus partidos recientes», de un dato que dice 10 goles en 10 partidos.

IA-384 lee una cuenta en un campo cuando el campo va después («dos de sus últimos seis en casa»). Ningún control leía la cuenta con el campo delante («Como local ha ganado cuatro de los últimos cinco») ni con el campo en medio («no ha ganado en casa en los últimos cinco»). IA-385 lee una racha con su número («ha ganado sus últimos cinco»), no sin él.

## Qué hace

1. **El campo dicho antes de la cuenta o dentro de ella** se juzga como IA-384: con el registro del equipo en el campo donde juega hoy, o con sus últimos resultados en orden en ese campo.
   - Solo cuando el campo es de la cuenta: delante de ella, con una coma, el nombre del equipo o un auxiliar en medio («Como local ha ganado…», «Como local, Cobresal ganó…»), o en medio de la frase («no ha ganado en casa en los últimos cinco»).
   - Nunca el campo del partido de hoy: «El City llega como visitante con cuatro victorias en sus últimos seis» no se juzga como registro fuera.
2. **Una racha sin número** («no ha ganado en sus últimos partidos», «tras perder sus últimos partidos», «llegan sin ganar en sus últimos encuentros») son dos partidos como mínimo. La sostienen los dos últimos resultados del equipo, su racha de ese tipo o, en un campo, su registro allí. «Ninguno de los dos» y «ambos» son los dos equipos.
3. **«Ha marcado en cada uno de sus partidos»** no se dice nunca: ningún dato lo dice.

No se juzga una racha contra el rival, en una competición ni de «un equipo que…», como en IA-385.

## Medido

**Repetición de 14 días en producción, solo lectura** (1.930 crónicas de lectores del 2 al 16-dic, con sus datos reconstruidos y sin llamar a ningún modelo):

- **Frases que ningún control quitaba antes:** 9, en 7 crónicas. Leídas a mano:
  - **2 falsas:** «West Ham no ha ganado en casa en sus últimos cinco partidos» (su registro en casa tiene una victoria) y «Al Ain … has not won away in its last six» (dos victorias fuera).
  - **6 que ningún dato citado da** (contando cada idioma): «Whitby Town ha perdido sus últimos partidos» y «El Gouna FC llega tras perder sus últimos partidos», citando una sola derrota; «Petrojet have not won in their last matches», citando sus resultados tercero a quinto como si fueran los últimos; «Qatar U23 empataron sus últimos partidos como local», de un registro en casa sin orden y con una derrota.
  - **1 discutible:** «Neither side has won in its recent matches» con, del Grasshoppers, solo su registro fuera.
- **5 más** que otro control ya quitaba (una frase sin sentido, otras sin dato o con el campo cambiado).
- **Ninguna crónica se retira.** En una, el párrafo de riesgos se queda vacío, y ese párrafo puede faltar.
- **Un fallo de la primera versión, corregido antes del PR:** leía «fuera de casa» y «away from home» como casa, por su «casa» y su «home». Quitaba cuatro frases ciertas (Charlton, Udinese, Sarıyer, Cardiff, sin victorias fuera). Ahora son fuera, y las cuatro pasan; están en las pruebas.

**La muestra v4 del 16-dic:** quita «Al-Fateh no ha ganado en casa en los últimos cinco», «tras no ganar como local en sus últimos cinco», «Häcken W no ha ganado en sus últimos partidos» y «Watkins, que ha marcado en cada uno de sus partidos recientes».

**Lo que sigue sin control** (anotado para el siguiente arreglo):

- «las derrotas que ha sufrido fuera», de un registro fuera sin derrotas: lo lee IA-415;
- «la racha sin derrotas de Chennaiyin en casa», con el nombre entre la racha y el campo: lo lee IA-415;
- una cifra de todos los partidos dicha de casa («sus 1,36 goles esperados por partido en casa»): lo lee IA-415;
- el cara a cara contado como racha («no ha ganado a Bucaramanga en sus dos últimos enfrentamientos»): lo lee IA-414;
- las frases que quedan sueltas al quitar la anterior («Antes…», «Otro…»).

## IA-413 · La frase que queda señalando a una que se quitó

Cuando los controles quitan una frase y la crónica se conserva (IA-264), la siguiente puede quedarse señalando a la que ya no está.

- **Medido en 14 días** (1.937 crónicas de lectores): 843 perdieron alguna frase y en 46 la siguiente quedó suelta.
  - 41 empezaban por «Antes…» y 40 por "Before that…": se quitaron los últimos resultados del equipo y quedaron los anteriores, que el lector toma por los últimos («Antes perdió 0-2 como visitante ante el Aberdeen…», justo debajo del nombre del equipo).
  - Las otras 4 empezaban por «Otro / Otra / Otros…» en los riesgos, tras quitar el primer rumor («Otro rumor sin confirmar sostiene…»).
- **Ahora** una frase que empieza señalando a la anterior («Antes», «Además», «Otro», «Sin embargo», "Before that", "Also"…) se quita también cuando la anterior se quitó, en los dos idiomas. Cuenta para el límite de un tercio de IA-264. «Su» y «sus» no se tocan: en el párrafo de un equipo son ese equipo.
- **Efecto medido:** de las 46 crónicas, 45 se conservan sin esa frase y 1 pasaría del tercio (se queda sin crónica del modelo).

## Despliegue

Sin interruptor ni migración. Las crónicas a la vista se repasan en la siguiente vuelta del trabajo, sin modelo (el repaso de IA-335 a IA-341): una frase que ya no pasa se quita, con el mismo rescate de IA-264.
