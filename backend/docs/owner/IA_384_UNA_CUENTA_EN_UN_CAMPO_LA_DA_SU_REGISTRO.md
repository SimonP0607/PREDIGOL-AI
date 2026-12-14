# IA-384 · Una cuenta en un campo la da su registro

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

La crónica de lectores tiene dos datos de resultados recientes de cada equipo: la **forma** (sus últimos seis partidos, en cualquier campo y en orden) y el **registro en su campo de hoy** (el del local en casa y el del visitante fuera: cuántos ganó, empató y perdió en esos partidos, sin el orden). Ningún control comprobaba una cuenta de resultados en un campo cuando la frase no citaba ese registro, ni el orden que se daba a entender con él. En los últimos 14 días, por ejemplo:

- «Dinamo llega con cuatro victorias en sus últimos seis partidos, mientras que **Lokomotiva ha ganado dos de sus últimos seis en casa**» (hoy, 14-dic). La frase cita solo las formas. Los dos triunfos son de partidos en cualquier campo.
- «**El Estrela ha ganado solo una vez en sus últimos seis partidos fuera de casa**». Su forma, la única que cita, tiene dos victorias, y en cualquier campo.
- «Leek Town **no ha perdido sus dos últimos partidos de liga como local**». Su forma termina en derrota y victoria.
- «Boluspor **perdió sus últimos cuatro encuentros en casa**». Su registro en casa son cinco partidos con un empate, y el registro no dice el orden; lo mismo pasa con «Zenit ha ganado sus últimos cuatro partidos en casa».

El control de cifras solo pide que cada número esté en lo citado, y IA-330 (la cuenta «K de sus últimos M» contra la forma) deja sin juzgar a propósito una cuenta en un campo, porque la forma no la da. IA-359 juzgaba las rachas en un campo («sin ganar en casa»), pero no las cuentas.

## Qué hace ahora

No pasa una frase que cuente resultados en un campo («K de sus últimos M en casa», «solo una vez en sus últimos M fuera de casa», «ganó sus últimos M como local», «no ha perdido sus dos últimos como visitante», "won two of their last five home matches") si lo que cita no lo da:

- **Con el registro de ese campo**, el del equipo en el campo donde juega hoy: una cuenta pasa si el registro es de M partidos con K de ese resultado, o si lo dice sin importar el orden (todos ganados para «ganó sus últimos tres»). Una racha («ganó sus últimos cuatro», «no ha perdido sus dos últimos») pasa si el registro no tiene nada de lo que la racha deja fuera y llega al menos a esos partidos.
- **O con sus últimos resultados citados**, leídos en orden y sin huecos, en ese campo.

Si la frase no pasa, se quita, como cualquier frase que no pasa un control, con el mismo rescate de siempre. Al escribir una crónica nueva, el modelo recibe el motivo en su segundo intento. Las crónicas a la vista también se repasan en cada vuelta del trabajo (IA-340), sin llamar a ningún modelo. Si un párrafo de riesgos se queda vacío, la crónica se conserva sin él.

No se juzga:

- una cuenta en cualquier campo («ha ganado cinco de sus últimos seis»);
- el campo del partido de hoy («juega en casa ante un Racing que ha ganado cinco de sus últimos seis»);
- una racha de las de IA-359 («sin perder en sus últimos cinco en casa»);
- una frase sin el número de partidos («en sus últimos partidos en casa»).

## Comprobado

- **En local:**
  - Prueba unitaria con las frases publicadas, en los dos idiomas.
    - Rechaza las de Lokomotiva, Estrela, Leek Town, Boluspor y Hajer.
    - Deja pasar las cuentas con su registro citado («tres victorias y dos empates en sus últimos cinco partidos como local» con un registro de 3-2-0), las rachas con su registro, una racha con sus resultados en orden, el campo del partido de hoy y una cuenta en cualquier campo.
  - La prueba de IA-330 decía que una cuenta en casa no se juzgaba. Ahora la juzga IA-384, así que la cambié para comprobar las dos cosas: IA-330 sigue sin juzgarla e IA-384 la rechaza.
  - Pasan las 1.008 pruebas de crónicas, lectura e historia. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura, sin llamar a ningún modelo y con el código de esta rama.
  - Repasé las 1.842 crónicas de lectores aceptadas del 30-nov al 14-dic, con sus datos reconstruidos desde el mismo paquete.
  - Hay 770 frases con una cuenta en un campo, en 345 crónicas.
  - Las cuentas con el registro de ese campo citado son casi siempre exactas: 640 de 644 dan las cifras del registro.
  - **Rechaza 16 frases de 9 crónicas** como primer motivo. Las leí todas: ninguna es cierta.
    - Seis son falsas: Estrela (tres), Hajer, y Wycombe (dos; su registro fuera tiene una sola derrota en seis).
    - Diez cuentan algo que ningún dato dice: Lokomotiva y Leek Town, sin registro en casa; Zenit y Boluspor, con un orden que el registro no da; Wolves, una diferencia de goles.
  - Otras 9 ya las rechazaba otro control, la mayoría IA-359.
  - En 5 crónicas el párrafo de riesgos se queda vacío y se conserva sin él. Ninguna se retira entera.
  - Ninguna crónica a la vista a las 12:30 UTC del 14-dic tiene una de esas frases. La de Lokomotiva – Dinamo que la decía (escrita a las 05:29 UTC) se reescribió a las 11:17 sin ella. Los lectores la vieron durante esas seis horas.
- **Un fallo encontrado al medir y corregido antes de abrir el PR.** La primera versión leía «empates» como el verbo «empatar» en «dos victorias y dos empates en sus últimos cuatro partidos fuera de casa». Así rechazaba 8 frases ciertas. La racha se lee ahora solo con un verbo («ganó», «ha perdido», «empataron»), nunca con su sustantivo ni su infinitivo. La segunda medición no rechaza ninguna frase cierta.

## Coste

En las crónicas ya publicadas no cuesta nada: el repaso no llama a ningún modelo. En las nuevas, una frase rechazada pide el segundo intento que ya existe (dos llamadas como mucho por crónica). Con el 0,5 % de las crónicas, sería menos de una llamada más al día, dentro del presupuesto de lectores.

## Lo que no hace

- No compara una cuenta en un campo con la forma: la forma no la da.
- No juzga una frase que no dice de qué equipo habla, si cita a los dos.
- No cambia lo que se le dice al modelo: las frases rechazadas le llegan como motivo en el segundo intento, como las de cualquier otro control.
