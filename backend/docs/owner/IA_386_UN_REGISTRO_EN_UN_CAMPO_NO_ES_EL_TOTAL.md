# IA-386 · Un registro en un campo no es el total de sus partidos allí

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

El registro de un equipo en un campo (`venue_record`: en casa para el local, fuera para el visitante) cuenta sus partidos en ese campo **entre sus diez últimos partidos** (`fbi.intel.dossier.N`). Son sus últimos partidos allí, no todos los de la temporada. La glosa del modelo dice «[wins], [draws] y [losses] en [n] partidos», y el modelo lo contaba como si fueran todos. En los últimos 14 días, por ejemplo:

- «Como local ha ganado sus cinco partidos disputados» (Benfica – SC Braga, 14-dic): el registro era de cinco partidos en casa entre los diez últimos del Benfica.
- «El Athletic ha ganado dos de sus tres partidos en casa» (6-dic) y «El Betis ha ganado uno y perdido uno de sus dos partidos en casa» (9-dic).
- «Swansea ha ganado una vez en sus cinco partidos como visitante en la Championship esta temporada»: el registro no es de una competición ni de una temporada.
- «Venezia … ha perdido los cuatro partidos que ha jugado como visitante» y "Sassuolo have lost all five of their away matches this season".
- «En sus últimos seis partidos suma tres victorias…, y ha ganado tres de sus cinco partidos como visitante»: cinco partidos fuera que no caben en los seis últimos.

Las cifras son las del registro, e IA-384 ya comprueba una cuenta de los últimos («dos de sus últimos seis en casa»). Lo que ningún dato da es que sean **todos** los partidos del equipo en ese campo, y así lo lee el lector.

## Qué hace ahora

Una cuenta de los partidos de un equipo en un campo dicha como su total no pasa: «sus N partidos», «todos sus partidos», «los N partidos que ha jugado», "all (N of) their home games", "their N away matches". Pasa si su propia parte de la frase dice que son los últimos o los registrados («sus últimos cinco partidos en casa», «sus tres partidos como visitante del periodo registrado», «de la muestra», "their last five home games"), como pide IA-381 a una cuenta de enfrentamientos.

- El campo tiene que estar dicho antes, en la misma parte de la frase («Como visitante ha ganado tres de sus cinco partidos»), o justo después, antes de cualquier coma («…sus cinco partidos en casa»).
- Si la frase no pasa, se quita como cualquier frase que no pasa un control, con el mismo rescate de siempre. Al escribir una crónica nueva, el modelo recibe el motivo en su segundo intento. Las crónicas a la vista también se repasan en cada vuelta del trabajo (IA-340), sin llamar a ningún modelo.

No se juzga:

- una cuenta sin total («ha ganado 5 de 5 partidos en casa», «en cuatro partidos»);
- una racha («sus cinco partidos seguidos en casa», "in a row"), que es de IA-384;
- un total de una competición con el campo de cada resultado detrás de una coma («ha ganado sus dos partidos en la copa, 2-0 como visitante… y 2-0 en casa…»);
- una frase que cita un cara a cara (es de IA-381) o una noticia (el total es de su fuente);
- una frase que no cita ningún resultado del equipo.

## Comprobado

- **En local:**
  - Prueba unitaria con las frases publicadas, en los dos idiomas: rechaza las de Benfica, Arouca, Rio Ave, Vasco, Mirassol, Black Bulls, Nagoya, Rapid y Gent; deja pasar las que dicen «últimos», «recientes», «registrados» o «de la muestra», las rachas, las cuentas sin total, la de Talasgücü en la copa y las que citan un cara a cara.
  - Una comprobación de que el control está conectado al de cada frase.
  - Pasan las pruebas de crónicas, el corpus de frases leídas a mano (IA-342) y las trampas. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura, sin llamar a ningún modelo y con el `job.py` de esta rama sobre el paquete desplegado.
  - Repasé las 1.849 crónicas de lectores aceptadas del 30-nov al 14-dic, con sus datos reconstruidos desde el mismo paquete. Hay 766 frases con un total de partidos, en 338 crónicas.
  - **Rechaza 505 frases de 230 crónicas** como primer motivo (265 en español y 240 en inglés). Otras 161 ya las rechazaba otro control, casi todas por «máximo goleador», de crónicas anteriores a IA-349.
  - Leí a mano una muestra de 50 en español y 20 en inglés: todas cuentan como el total los partidos del registro en un campo.
  - En una crónica se queda vacío el párrafo de riesgos (en inglés), que puede faltar. Ninguna crónica se retira.
  - De las crónicas del 14-dic, 11 partidos pierden alguna frase.
- **Un fallo encontrado al medir y corregido antes de abrir el PR.** La primera versión rechazaba «Talasgücü Belediyespor ha ganado sus dos partidos en la Türkiye Kupası, 2-0 como visitante… y 2-0 en casa…», que cuenta un total de la copa con el campo de cada resultado. Ahora el campo tiene que ir antes en la misma parte de la frase o justo después del total.

## Coste

En las crónicas ya publicadas no cuesta nada: el repaso no llama a ningún modelo. En las nuevas, una frase rechazada pide el segundo intento que ya existe (dos llamadas como mucho por crónica). Con el 12 % de las crónicas, serían unas 15 o 20 llamadas más al día, unos US$ 0,05, dentro del presupuesto de lectores.

## Lo que no hace

- No cambia la glosa del modelo («[n] partidos»). Decirle que el registro son sus últimos partidos en ese campo evitaría la mayoría de los rechazos, pero cambia la instrucción y antes habría que medirlo en el laboratorio.
- No comprueba si un total es cierto por otra fuente: ningún dato de la crónica lo da.
