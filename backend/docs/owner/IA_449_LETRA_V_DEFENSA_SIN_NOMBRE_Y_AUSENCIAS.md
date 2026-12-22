# IA-449 a IA-451 · La «V» de las letras de la forma, la defensa sin nombre y la ausencia que no da ningún dato

*Intelligence, 17-dic-2026. Salen de la undécima muestra de la v4 en el laboratorio: 24 partidos nuevos, escritos con el código de IA-445 a IA-448 (#904). La muestra dio 20 de 24 aceptadas (83,3 %; los 4 rechazos fueron justos) y 0 inválidas. En la lectura a mano de las 20, 3 tenían frases falsas. Son controles comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **La «V» de las letras de la forma (IA-449).** «Cleethorpes Town suma una secuencia de GVVDVV» de una forma LWWLWW, y «Leek Town suma una secuencia de EDDEVE» de LDDLWD. Las dos secuencias están mal. IA-436 rechaza en español las letras de la forma, pero en su lista faltaba la «V» de «victoria».
- **La defensa sin nombre (IA-450).** «Conviene observar si Ironi Tiberias mantiene su producción ofensiva de 1,17 goles por partido frente a una defensa que ha encajado 1,33 por encuentro.» La defensa con la que se mide es la del Ironi Kiryat Shmona, que encaja 0,83. El 1,33 es lo que encaja el propio Ironi Tiberias. IA-433 e IA-446 solo miran una cifra unida al nombre de un equipo.
- **La ausencia que no da ningún dato (IA-451).** «Los puntos a seguir son si el Trabzonspor puede sobrellevar la ausencia de Mohamed Salah, que ha marcado 4 goles en 9 partidos recientes.» La frase cita sus goles, pero ningún dato lo da de baja. Las noticias que lo dicen son rumores, y el párrafo de riesgos ya los contaba así. Es un rumor contado como hecho (regla 2 del §21).

## Qué hace

- **IA-449:** la «V» entra en las letras que se rechazan en español. Una palabra del nombre de un equipo no se lee como letras («el VVV», de VVV Venlo; «GVVV», de GVVV Veenendaal).
- **IA-450 (`FIGURE_OF_UNNAMED`):** en una frase que nombra a un solo equipo, la cifra de la defensa, el ataque o el equipo al que se enfrenta sin nombrarlo («frente a una defensa que ha encajado 1,33», "against a defence that has conceded 1.33") es la del otro equipo. Si es del equipo nombrado y no del otro, se rechaza, igual que en IA-433.
- **IA-451 (`ABSENCE_UNCITED`):** en una frase que no cita ninguna noticia, un jugador de la crónica dado por ausente («la ausencia de X», «la baja de X», "the absence of X", "X's absence") tiene que estar en una baja citada. Si la frase cita noticias, la juzgan los controles de noticias.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las cuatro frases: las dos secuencias de letras, la defensa del Ironi Kiryat Shmona y la ausencia de Salah. El código desplegado las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos):**
  - IA-449: 1 frase de 1.988 crónicas de lectores («con una secuencia de V, E, D, V, E, D»); en la v4, ninguna. Las frases con «VVV» o «GVVV» de nombres de equipo pasan.
  - IA-450: 3 frases de 2 de las 65 v4, las tres falsas: «…la capacidad goleadora de Kilmarnock… frente a una defensa que ha recibido 2,17 goles por partido» (el 2,17 es del Kilmarnock; el Motherwell encaja 1,0) y «El ataque de la Real Sociedad se medirá ante una defensa que ha recibido 2,33 goles por partido» (el 2,33 es de la Real Sociedad; el Villarreal encaja 1,83). En las de lectores, ninguna.
  - IA-451: ninguna frase.
- Una primera versión de IA-449 rechazaba «GVVV» y «VVV» de nombres de equipo, y una de IA-451, dos frases de riesgos que citaban noticias en las que el jugador sale escrito de otra forma («Julius Mar Julius»). Lo corregí antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones, así que no se reescribe ninguna crónica por ello. El repaso de las crónicas a la vista quitará la frase de letras de la crónica de lectores que la tenga, si sigue a la vista.
