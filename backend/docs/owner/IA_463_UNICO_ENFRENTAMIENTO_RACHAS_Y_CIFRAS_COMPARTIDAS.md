# IA-463 a IA-466 · Un «único enfrentamiento» que no lo es, la cuenta de una racha, una cifra para dos y los goles sumados

*Intelligence, 17-dic-2026. Salen de la lectura a mano de la decimocuarta tanda del laboratorio (24 partidos nuevos, con el código de IA-453 a IA-462): 21 aceptadas y 0 inválidas, y en 4 de las 21 quedaba una frase falsa. Tres son errores ya conocidos dichos con palabras que los controles no leían; la cuarta la causó una instrucción mía de IA-453. Los controles son comunes: valen para la crónica de lectores y para la v4.*

## Qué pasaba

- **«Su único enfrentamiento reciente» (IA-463).** «Su único enfrentamiento reciente fue el empate 1-1 en Colon Santa Fe, y antes Colon Santa Fe ganó 2-1 en Madryn hace 5 meses.» Deportivo Madryn y Colón tienen cinco enfrentamientos en el historial, y la misma frase cuenta dos. La culpa es de IA-453: para el caso de un solo enfrentamiento le di a la v4 las palabras «el único enfrentamiento entre ambos», y el modelo las copió en un historial de cinco. Es el mismo problema que IA-453 corrigió: un ejemplo entre comillas en las instrucciones acaba en las crónicas.
- **«Su racha de seis derrotas seguidas fuera de casa» (IA-464).** Cheshunt perdió sus seis últimos partidos, pero fuera de casa solo hay cinco en su registro (cinco derrotas). IA-359 leía la cuenta de una racha después («sin perder en sus últimos seis») o con «partidos» delante («seis partidos sin ganar»), no justo antes de «derrotas seguidas». Sin cuenta, el registro de cinco derrotas fuera bastaba para darla por buena.
- **«Bernardo Vilar y B. Davis, con 4 goles en 8 partidos recientes» (IA-465).** Los 4 goles en 8 partidos son de B. Davis; Bernardo Vilar lleva 2 en 7. La cifra es de uno de los dos y la frase se la cuelga a ambos. Ningún control miraba una cifra dicha para dos nombres.
- **«Solo un gol marcado en sus dos últimos partidos fuera de casa» (IA-466).** Los dos últimos partidos de Horoya fuera fueron 0-0 y 0-1: no marcó ninguno (el gol es el que encajó). «Un» y «dos» no son cifras que el control de números lea («los dos equipos»), e IA-445 lee los goles de un resultado, no los de varios.

## Qué hace

- **IA-463:** «su único enfrentamiento», "their only meeting" se rechaza cuando el historial de la historia tiene más de un enfrentamiento. Se quedan «los dos únicos enfrentamientos» de un historial de dos (es su cuenta) y el único de algo dicho al lado («el único duelo del fin de semana», «el único enfrentamiento de esta temporada», «el único que ganó…»). Y la v4 deja de recibir las palabras de IA-453; en su lugar, el enfrentamiento más reciente se dice «su último enfrentamiento», que es cierto haya uno o varios (sin ninguna palabra para él, el modelo volvió a escribir «sus últimos 1» en dos partidos del laboratorio).
- **IA-464:** la cuenta dicha justo antes de una racha de victorias o derrotas («seis derrotas seguidas», "six straight defeats", "six defeats in a row") es la de la racha. El registro del campo la sostiene solo si tiene al menos esos partidos, como ya pasaba con la cuenta dicha después.
- **IA-465:** una cifra colgada de dos goleadores nombrados juntos («A y B, con…», «…que suman…», "A and B, with…") debe ser de los dos. Con «respectivamente» cada uno tiene la suya, y con el verbo en singular («…que ha marcado…») es del segundo: se quedan.
- **IA-466:** los goles marcados o encajados en los últimos [K] partidos de un equipo (en un campo, si se dice) se suman de sus resultados en la historia, en orden. Si hay al menos K, «(solo) un gol marcado» debe ser la suma; «no ha marcado más de un gol» debe cumplirse en cada uno de los que haya. Los goles de un jugador («Matanović ha marcado 7 goles en sus últimos 10 partidos») son de su ficha de goleador y no se suman.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase con lo que quede suelto detrás.

## Medido

- **En la muestra:** con sus datos reales, en el servidor, la rama rechaza las cuatro frases y el código fusionado (#908) las deja pasar.
- **En las crónicas guardadas del 3 al 17-dic (solo lectura, con sus datos reconstruidos; 2.058 crónicas de lectores y v4):** comparé el control completo de las 8.119 frases que estas reglas podían leer, con el código de #908 y con el de la rama. Solo cambian 2 frases, que ahora se rechazan: «Lorient no ha marcado más de un gol en sus últimos seis partidos» y su versión en inglés, de una crónica v4 en sombra, falsas (uno de sus tres últimos partidos fue un 2-0). Ninguna frase de lectores cambia.
- El «único enfrentamiento» con más de uno no aparece en las crónicas de lectores: de 152 «únicos», 150 son de un historial de uno y los otros dos son los que la regla deja («los dos únicos enfrentamientos registrados» de un historial de dos, «el único duelo del fin de semana…»).

## Laboratorio de la v4 (sus instrucciones cambian)

Con los mismos partidos de la decimocuarta y la decimotercera tanda, solo con presupuesto de laboratorio (US$ 0,27 en cuatro brazos):

| Código | 14.ª tanda (24) | 13.ª tanda (24) |
|---|---|---|
| Antes (#908 y #907) | 21 aceptadas (87,5 %), 0 inválidas | 23 (95,8 %), 0 |
| Sin palabras para el último enfrentamiento | 22 (91,7 %), 0 | 21 (87,5 %), 0; dos caen por «sus últimos 1» |
| Con «su último enfrentamiento» (este PR) | 21 (87,5 %), 0 | 21 (87,5 %), 0; ninguna por «sus últimos 1» |

- Sin ninguna palabra para él, el modelo volvió a escribir «sus últimos 1» en dos partidos de un solo enfrentamiento. Con «su último enfrentamiento», de los cinco partidos de un solo enfrentamiento de las dos tandas, cuatro salen bien; el quinto dice «En sus últimos 3 enfrentamientos» (Budapest Honved – Gyori ETO), que se para en el PR siguiente.
- Una rechazada de la 13.ª lo fue por IA-465 con «Tiago Araujo y K. Ingason, con 2 y 4 goles en sus partidos recientes», que da a cada uno el suyo. Corregido: «2 y 4» cuenta como «respectivamente».
- Lectura a mano de las 21 aceptadas de la 14.ª con este PR: las cuatro frases falsas ya no están. Quedan 3 de otros tipos, para el PR siguiente: una racha de «un equipo que no pierde en sus últimos tres partidos», que es la del rival y no es cierta (Kyoto Sanga – Fagiano Okayama); el «En sus últimos 3 enfrentamientos» de un historial de uno; y unos goles esperados de todos los partidos colgados de «la solidez de ST Mirren en casa».

## Despliegue

Sin interruptor ni migración. La entrada y las instrucciones de la crónica de lectores (v3) no cambian. Las de la v4 sí (solo laboratorio, medido arriba): pierden las palabras de IA-453 y ganan «su último enfrentamiento». Va encima de #908.
