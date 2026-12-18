# IA-470 a IA-472 · El campo donde hoy no juega, la victoria «local» o «visitante» de un enfrentamiento y un cierre apoyado en un goleador que no juega

*Intelligence, 17-dic-2026. Salen de la lectura a mano de la decimoquinta tanda de la v4 en el laboratorio (24 partidos escritos con el código de #910, 18 aceptadas) y de leer contra sus datos 14 días de crónicas de lectores. IA-470 e IA-471 son controles comunes: valen para la crónica de lectores y para la v4. IA-472 es de la v4.*

## Qué pasaba

- **Un equipo contado en el campo donde hoy no juega (IA-470).** «Cove Rangers ha encajado 2,50 goles por partido en sus últimos 6, así que su defensa en casa será puesta a prueba…», de un Cove Rangers que hoy juega fuera, y «Hay que seguir la forma de Wimborne Town como visitante…», de un Wimborne Town que hoy juega en casa. La historia da el registro de cada equipo solo en el campo donde juega hoy (el del local en casa y el del visitante fuera), así que lo otro no lo da ningún dato: casi siempre es el modelo, que cambia los equipos. En las crónicas de lectores pasaba lo mismo: «El rendimiento de Celtic como visitante en la Premiership ha sido irregular…», de un Celtic que juega en casa.
- **Un enfrentamiento contado como victoria del local o del visitante, al revés (IA-471).** «El último duelo fue una victoria visitante del City por 0-3…», de un 0-3 en el campo del City; «una victoria local de Universitario por 2-1», de un 2-1 que Universitario ganó fuera; "a 0-1 home defeat to Derby", de un 0-1 que el Derby ganó en casa. «Victoria visitante», «derrota local» o "home win" dicen quién jugó en casa ese partido y si ganó. IA-336 solo leía el campo dicho de un equipo nombrado.
- **Un cierre apoyado en un goleador que no juega (IA-472).** «Los 2 goles de Marc Gual en 7 partidos recientes son la referencia ofensiva del Kairat Almaty», en el cierre de una crónica cuyo párrafo de bajas dice, con dos medios, que Marc Gual no jugará. El cierre no puede citar noticias, así que nunca puede explicarlo.

## Qué hace

- **IA-470:** «la forma / el rendimiento / el registro / la racha / la defensa… de X como visitante / fuera de casa / en casa / como local / a domicilio», y "X's home / away form" o "record on the road", se rechazan si X hoy juega en el otro campo. De quién es: del equipo nombrado entre la palabra y el campo; si no, del nombrado justo detrás con «de»; si no, del último nombrado antes. Si no se sabe, no se juzga. Se quedan: una cuenta en medio («una racha de tres victorias fuera de casa», que leen IA-359 e IA-384), un resultado con su marcador, los dos campos juntos («en casa y fuera», "home and away"), «en casa del X», una frase que cita un resultado del equipo en ese campo (lo que dice se apoya en él), una frase sobre los enfrentamientos o que cita una noticia, y un partido en campo neutral.
- **IA-471:** «victoria / triunfo / derrota / goleada local o visitante» y "home / away win / defeat" se juzgan con el enfrentamiento citado: el del marcador dicho con ellas o, si no, el de su «hace N meses». Se rechaza solo si todos los que pueden ser lo contradicen. Se quedan: lo dicho de ningún enfrentamiento («ninguna victoria visitante», "no away wins"), «del visitante actual», un empate, un enfrentamiento sin campo conocido y una frase que cita un resultado reciente.
- **IA-472 (solo v4):** un cierre que cita al máximo goleador se rechaza si el proveedor lo da de baja, o si una noticia contada (confirmada o probable) sobre quién juega dice que no jugará, salvo que el propio cierre cuente su ausencia junto a su nombre («sin Marc Gual…», «la baja de su máximo goleador…»). Una noticia que dice además que está disponible o que vuelve no cuenta («Zabiri entrenó con normalidad… se espera que esté disponible»), y una duda tampoco.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase.

## Medido

- **En el laboratorio, con sus datos reales (en el servidor, solo lectura):** la rama rechaza las cuatro frases falsas de la tanda que estas reglas leen (Cove Rangers, las dos de Wimborne Town – Sholing y el cierre de Marc Gual), y el código de #910, el desplegado, las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic** (solo lectura, con sus datos reconstruidos a la hora de cada una; 2.005 crónicas de lectores y 65 de la v4 en sombra): comparé el control completo de las 2.652 frases que estas reglas pueden leer, con #910 y con la rama. Cambian 26, todas de pasar a rechazada, y ninguna al revés:
  - **IA-471:** 23 frases de 18 partidos (16 en español y 7 en inglés; 4 de la v4 en sombra). Las leí a mano contra sus enfrentamientos y todas son falsas o engañosas: «…terminó 0-1 con victoria visitante de Bristol Rovers», que ganó en casa; «El último duelo fue una victoria local de Universitario por 2-1», que ganó fuera; «La última visita fue hace tres meses, con victoria local 6-1», de un 6-1 del visitante.
  - **IA-472:** el cierre de Dundee – Falkirk de la v4 en sombra, en los dos idiomas, apoyado en J. Murrell, que una noticia probable da como ausente.
  - **IA-470:** una frase de lectores sobre los datos: "Blackpool's home record is not part of this match, as the venue record covers only their away matches".
- La primera versión de IA-470 rechazaba también el cierre de Celtic – ST Johnstone de la v4 en sombra: «El rendimiento de Celtic como visitante en la Premiership ha sido irregular, con una derrota ante Heart Of Midlothian…». Esa frase cita la derrota fuera de casa, así que lo que dice se apoya en ella. Lo corregí antes del PR: una frase que cita un resultado del equipo en ese campo se queda.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Va encima de #910.
