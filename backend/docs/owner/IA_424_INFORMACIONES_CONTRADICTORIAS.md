# IA-424 · «Informaciones contradictorias» solo cuando lo son

*Intelligence, 16-dic-2026. Sale de leer a mano crónicas de lectores del 16-dic y de la muestra v4 del laboratorio (17:00 UTC). Es una regla del código: vale para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

Las crónicas llaman «contradictorias» a noticias que no se contradicen. Ejemplos reales de las dos últimas semanas:

- «Hay informaciones contradictorias sobre la baja de Juan Bernat en el Eibar»: las dos noticias dicen que es baja.
- «…se contradicen sobre Satka, Tanase, Christou y Mayambela» (Omonia): cada noticia habla de un jugador distinto.
- «Las informaciones no coinciden sobre la sanción de Mahamadou Susoho»: es el mismo jugador escrito de dos maneras, sancionado en las dos.
- «Informaciones contradictorias indican que Truter califica la preparación de buena»: hay una sola noticia.
- «Las informaciones sobre Van Dijk son contradictorias»: una dice que hay una leve hinchazón y que su estado es incierto, la otra que es duda.

Quién decide si dos noticias se contradicen ya está escrito en el código: el clasificador de noticias compara las del mismo jugador y, si dicen lo contrario con fuentes parecidas, las marca como CONTRADICTORIA. De 357 frases en español que decían «contradictorias» o algo igual, solo 7 citaban una noticia marcada así.

## Qué hace

- Una frase que llama contradictorias a las noticias que cita («hay informaciones contradictorias», «no coinciden», «las fuentes difieren», «se contradicen», "conflicting reports", "reports conflict", "sources differ") se rechaza si ninguna está marcada CONTRADICTORIA.
- Se queda si una de ellas lo está.
- Se queda también si la propia noticia citada cuenta el choque, en el idioma en que la escribió la investigación: «aunque otras fuentes lo dan de baja», «notizie discordanti», una noticia en chino que dice que los dos informes se contradicen.
- Al modelo se le dice por qué en su segundo intento: un rumor se llama rumor («rumor sin confirmar»), no contradicción.
- Lo que hará el modelo con ese aviso no está medido: tras el despliegue comparo la aceptación y la cobertura de las crónicas de lectores de las 24 horas siguientes con las de los días anteriores.

## Medido (solo lectura, crónicas guardadas del 2 al 16-dic)

- **Lectores (v3), 1.974 crónicas:** se rechazan 271 frases en español y 236 en inglés, de 268 crónicas (14 %).
- **Leídas a mano 30 de las españolas** (una de cada nueve):
  - 23 llamaban contradictorias a noticias que coinciden, de jugadores distintos o a una sola.
  - 6 veían una diferencia cierta que el clasificador no marca: dos nombres para el entrenador de Dibba Al Hisn, «en duda» frente a «fuera», un rumor de vuelta frente a una baja que confirma el club.
  - 1 citaba una noticia que ya contaba el choque, en alemán («andere Quelle … meldet ihn als out»). La versión final de la regla la deja pasar.
- **Con el repaso de las crónicas a la vista:**
  - 31 crónicas pierden la frase y se conservan.
  - 49 se retiran porque era su única frase de riesgos, y se vuelven a escribir en su turno.
  - El resto ya cambiaba o se retiraba sin este cambio.
  - Al desplegar solo se repasan las de partidos por jugar, que son las de uno o dos días: se esperan unas pocas retiradas (en los 14 días medidos salen 3 o 4 por día).
- **v4, 65 guardadas:** 4 frases de 4 crónicas. En la muestra del laboratorio de hoy se rechazan las dos:
  - la de Pogoń («varios jugadores… estarían enfermos y otros con dudas»), falsa;
  - la de Fernández Frasica («isquiotibial derecho o izquierdo según la fuente»), una diferencia de detalle cierta, que el modelo puede contar con cada fuente.
- **Coste:** 3 de cada 4 crónicas de lectores ya hacen un segundo intento. El cambio añade un segundo intento a parte del resto, dentro del presupuesto de lectores: la v3 lleva US$ 8,80 en diciembre.

## Lo que se pierde

El 6-dic medí una regla parecida, que dejaba pasar también dos noticias con estados distintos. Acertaba en dos de cada tres y no la propuse; tampoco la instrucción nueva de IA-317, que bajaba la aceptación. Esta solo deja pasar el veredicto del clasificador o la noticia que cuenta el choque. De las 30 leídas, la versión final rechaza 29 y acierta en 23; en las otras 6 la frase se reescribe con cada noticia y su fuente, y el dato no se pierde.

Algunas frases veían una diferencia de verdad que el clasificador no compara: dos nombres distintos para el entrenador de Dibba Al Hisn, o «en duda» frente a «no debería entrar en las cuentas». Ya no se dice «contradictorias»; cada noticia se sigue contando con su fuente y su estado, y el lector ve las dos.

## Pendiente (no lo trata este cambio)

- «Como visitante, el equipo suma dos victorias y cuatro empates en ocho partidos, sin derrotas» (SC Delhi, 16-dic): las cuentas son de su registro como visitante, que tiene dos derrotas; el «sin derrotas» es de sus últimos seis partidos. Pasó una vez en 14 días.
- Lo pendiente de IA-423: la cuenta dicha después de «en sus últimos 6» y la racha en infinitivo.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones.

- Las crónicas de lectores a la vista se repasan en la siguiente vuelta del trabajo, sin modelo. Las que pierden su única frase de riesgos se retiran y se vuelven a escribir en su turno.
- Para UX no cambia nada de forma.
