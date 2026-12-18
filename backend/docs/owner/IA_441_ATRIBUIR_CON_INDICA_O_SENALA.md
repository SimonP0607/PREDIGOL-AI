# IA-441 · «Sports Mole indica que…» atribuye la noticia a su medio

*Intelligence, 17-dic-2026. Sale de las crónicas de lectores de la mañana del 17-dic: la de un partido de la Copa del Rey con el Real Madrid se rechazó entera por un control que no reconocía la atribución.*

## Qué pasaba

Una noticia «probable» (un medio la da, pero no es oficial) solo puede contarse atribuida: «según Marca…», «informa AS…». Si no, el control la rechaza como «un dato probable contado como hecho».

El control conocía pocas palabras de atribución (según, informa, apunta, publica, medios, prensa, podría…). No conocía los verbos con que se nombra al medio. La crónica del 17-dic decía, por ejemplo:

- «Sports Mole y El Desmarque indican que Rodrygo y Raúl Asencio están de baja por lesión, y Sport señala que Huijsen tiene un esguince de rodilla.»
- «Mundo Deportivo indica que Vinicius es duda y no se ejercitó con el grupo.»

Las cinco frases de las noticias en español se rechazaron, entre ellas los tres riesgos. Con los riesgos vacíos, la crónica entera se perdió. El inglés pasaba porque decía "according to".

## Qué hace

- Cuentan como atribución los verbos con que la frase pone la noticia en boca de su medio. En español: «indica», «señala», «asegura», «afirma», «revela», «adelanta», «sostiene» y «de acuerdo con». En inglés: "says", "claims", "suggests", "indicates", "reveals" y "writes".
- No cuentan:
  - «confirma»: una noticia probable no está confirmada;
  - «cuenta»: «no cuenta con» dice un hecho;
  - «dice»: «se dice» es la forma de contar un rumor;
  - "said" y "states": el nombre de un jugador que solo sale en la noticia no se quita de la frase, y «Saïd» se lee como "said".
- El control solo puede aceptar más frases, nunca rechazar otras nuevas. Lo demás sigue igual: un rumor va en los riesgos y se dice rumor; una baja dudosa no se cuenta como segura.

## Medido

En las crónicas guardadas del 3 al 17-dic (v3 y v4) hubo 24 frases rechazadas por este control. Con IA-441, este control dejaría pasar 8:

- las cinco de la crónica del Real Madrid;
- «Paulo Otavio aparece con una lesión de tobillo, pero las fuentes no indican si se pierde el partido» y su inglés ("…the sources do not say whether he will miss the match");
- "FC Tokyo's coach suggests fresh players in the line-up without naming them".

Las otras 16 siguen rechazadas: cuentan la noticia sin atribuirla (entre ellas dos de un Wesley Saïd que la primera versión daba por atribuidas por su nombre).

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello.
