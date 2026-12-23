# IA-534 · Los rivales que ha enfrentado cada equipo y la estadística en la que destaca

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor y sin migración.**

Es el paso 4 del tercer eje. Del nivel A de la crónica: «rivales enfrentados y dificultad de esos partidos» y «estadísticas que realmente merecen atención».

## Qué pasaba

- La crónica contaba los últimos resultados con el nombre del rival, pero no dónde está ese rival. Cinco partidos contra los cinco últimos se leían igual que cinco contra los cinco primeros.
- De las cifras de un equipo contaba las que el modelo elegía, sin decir cómo quedan frente a los demás.

## Qué hace ahora

Dos frases que escribe el código en el párrafo de cada equipo:

> En sus últimos 5 partidos de este torneo, Ross County ha sumado 15 puntos de 15 posibles ante rivales que hoy son 2.º, 4.º, 5.º, 8.º y 10.º de la tabla.
>
> Ningún equipo de la tabla marca más goles que Ross County: 3,32 por partido (63 en 19 partidos).

| Frase | Cuándo sale |
|---|---|
| Rivales enfrentados | Partido de una tabla de 9 equipos o más; el equipo ha jugado 5 partidos de esa fase y sus resultados guardados cuadran, victoria por victoria, con su fila de la tabla |
| Estadística en la que destaca | El equipo está solo en un extremo de la tabla en una cifra (el que más o el que menos); una sola por equipo; todos los equipos con 8 partidos o más |

Cifras que se comparan:

| Cifra | De dónde sale |
|---|---|
| Goles marcados y recibidos por partido | De la propia tabla |
| Córners por partido | De las estadísticas del proveedor |
| Tiros a puerta, a favor y en contra | De las estadísticas del proveedor |

- **Las del proveedor solo se comparan si las da de al menos 4 de cada 5 partidos de todos los equipos.** Con estadísticas de unos partidos sí y otros no, no se ordena a nadie.
- **«Solo» es estrictamente por delante del siguiente**, también con los dos decimales que ve el lector. Un empate en cabeza no destaca a nadie.
- **Los puestos, nunca «calendario fácil». La cifra y sus partidos, nunca lo que hará en este partido.**
- **Al modelo no se le envía.** No cambia lo que escribe ni lo que cuesta.
- **La frase de los rivales es una más:** no quita ninguna de las que ya había. La estadística ocupa uno de los tres lugares que el párrafo ya tenía.

## Medido con esta versión, sin escribir nada

| Qué | Resultado |
|---|---|
| Partidos de los próximos tres días | 171 |
| … con tabla de su fase | 156 |
| Equipos con la frase de los rivales | 312 de 312 |
| Equipos con una estadística en la que destacan | 64 (1 de cada 5) |
| … por goles marcados o recibidos | 48 |
| … por córners | 9 |
| … por tiros a puerta | 7 |
| Tiempo de construir el dato | 12 ms por partido |
| Crónicas del modelo a la vista con tabla | 5 |
| … que se conservan y ganan las frases sin llamar al modelo | 5 |
| Palabras de esas crónicas, de media | de 352 a 434 |

## Qué verá el lector el día del despliegue

Los paquetes de datos se reconstruyen en la siguiente pasada. Las crónicas ya publicadas no se vuelven a pedir al modelo: se guardan de nuevo con sus mismas frases y las del código al final del párrafo de cada equipo. Coste: cero.

## Lo que no cubre

- **Copas y fases sin tabla, y tablas de menos de 9 equipos.** No hay puestos que contar.
- **Las primeras jornadas:** hacen falta 5 partidos para los rivales y 8 para la estadística.
- **Tarjetas y tiros totales no se comparan.** Las dos fuentes que los dan no coinciden. Queda para el eje 6 (mercados y líneas).
- **La crónica por párrafos (v4) no las lleva todavía.** Va con el paso 5.
