# IA-561 · El banco del equipo y la procedencia de cada dato

**Estado (26-dic-2026): hecho en código y probado en local. Sin interruptor ni migración. En sombra: ningún lector ve nada nuevo y ningún pick cambia.**

Quinto eje del dueño («Noticias, investigación y fuentes»), paso 5: sus puntos 8.2 («Procedencia y vigencia») y 8.3 («Banco permanente de conocimiento»). Del pedido del 24-dic-2026: «Diseña un banco que reutilice los hechos vigentes y detecte cuándo deben actualizarse. Evita duplicados y conserva el historial de cambios.»

## Qué pasaba

La investigación de producción investiga un partido. Cada dato queda atado a ese partido, y el siguiente partido del mismo equipo empieza de cero: una baja que el club dio para seis semanas se sabe en el partido para el que se leyó la página y, tres días después, solo si una página del partido nuevo la repite. Los datos ya se guardan para siempre; faltaba leerlos por equipo y jugador, y saber cuáles siguen valiendo.

## Lo medido (producción, 26-dic-2026, solo lectura)

Cada «es baja» que dijeron internet o el parte del proveedor para un partido, llevado a los partidos siguientes de su equipo mientras ninguna convocatoria oficial nombrara al jugador, y contrastado con la convocatoria oficial de cada partido siguiente. Datos de 60 días; partidos de los últimos 35 días con convocatoria completa (18 o más); 2.509 equipos. Lo calcula el mismo código que construye el banco (`measure`).

| Qué dice del jugador la investigación del partido nuevo | Casos | No estuvo en la convocatoria |
|---|---|---|
| Lo vuelve a dar de baja | 5.143 | 90,5 % |
| Nada: la baja viene arrastrada del partido anterior | 3.001 | 81,7 % |
| … lleva 0, 1, 2 o más convocatorias perdidas desde la noticia | 1.643 · 735 · 623 | 78,0 % · 84,6 % · 88,1 % |
| … venía convocado en la mitad o más de las listas | 847 | 69,4 % |
| … venía convocado en menos de la mitad | 211 | 79,1 % |
| … no venía convocado nunca | 959 | 90,7 % |
| … la última noticia tenía más de 30 días | 157 | 84,7 % |
| Dice que es duda | 255 | 57,6 % |
| Dice que está disponible | 182 | 6,6 % |
| Sanción dicha para un partido anterior | 499 | 27,5 % |
| Baja que aparece por primera vez en este partido | 3.186 | 85,5 % |

Para comparar: un jugador cualquiera de una plantilla se queda fuera de una convocatoria el 38,2 % de las veces (114.600 casos, 35 días).

Qué dice la medición:

- Una lesión de la que nadie ha vuelto a hablar **no es un dato del partido nuevo**: uno de cada cinco de esos jugadores ya volvió, y tres de cada diez entre los que venían jugando. Tampoco es nada: se cumple cuatro de cada cinco veces.
- Una sanción es de su partido. No se arrastra.
- Una noticia más nueva que dice «disponible» termina la baja.
- La antigüedad no la debilita: las de más de 30 días se cumplen igual que las recientes. Lo que la termina es la convocatoria o una noticia nueva, no el calendario.

## Qué hace el banco (`team-bank-v1`)

Lee, de lo ya guardado, todo lo que se dijo de quién juega en los partidos de un equipo de los últimos 60 días, y lo recorre partido a partido junto con cada convocatoria oficial.

| Regla | Qué hace |
|---|---|
| Qué entra | Un «es baja» de internet o del parte del proveedor, leído antes del inicio de su partido, con el jugador identificado: por su identificador (IA-553) o, en los datos anteriores, por su nombre contra las dos plantillas del partido. Si las plantillas no saben quién es, no entra |
| Qué lo termina | Una convocatoria oficial posterior que nombra al jugador (titular o banquillo), o una noticia más nueva que dice que está disponible |
| Qué se arrastra a un partido | La lesión cuya última noticia es de un partido anterior, hasta 60 días. Nunca una sanción |
| Qué dice el propio partido | Lo que diga su investigación manda: «baja» si alguna fuente lo dice; si no, «disponible»; si no, «duda» |
| Una línea por jugador | Lo digan las páginas que lo digan y para los partidos que sea: última noticia, desde cuándo, quién lo dijo, cuántas convocatorias se ha perdido y contra qué convocatoria se comprobó por última vez. Lo anterior es su historial |

**Estado de vigencia de cada dato** (se calcula al leer, no se guarda, porque cambia solo con cada convocatoria y cada noticia):

| Estado | Qué significa |
|---|---|
| Vigente | Dicho para el partido que se prepara |
| Arrastrada | Dicha para un partido anterior; nadie ha vuelto a hablar del jugador y ninguna convocatoria lo ha nombrado |
| Superada | Una noticia más nueva dice otra cosa |
| Caducada | Sanción de otro partido, o más de 60 días sin noticia |

**Cuándo hay que actualizar** (`due`): las bajas arrastradas de jugadores que venían convocados, en los partidos de las próximas horas. Son lo primero que una búsqueda del partido debería resolver. A las 9:51 p. m. del 25-dic (hora de Colombia): 239 partidos en 72 horas, 77 con alguna, 265 bajas por confirmar.

**Todo a fecha de un momento.** Un dato leído después de ese momento, o después del inicio de su propio partido, no cuenta; una convocatoria leída después, tampoco. El banco de un partido ya jugado, pedido a la hora de su inicio, es el que era entonces.

## Ejemplo real (26-dic, 7:30 a. m., hora de Colombia)

| Equipo | Dicho para este partido | Arrastrado | Ya no vale |
|---|---|---|---|
| Aston Villa (ante el Leeds) | 4 bajas, tres fuentes y el parte del proveedor cada una | 1: una lesión que dio el parte del proveedor para el partido del 21-dic | — |
| Leeds | 3 bajas y 4 dudas | — | 1: la baja de un delantero del 19-dic (cinco fuentes); hoy una fuente lo da como duda |
| Bolton (ante el Burnley) | Nada | 3 lesiones, dos de jugadores que venían convocados | — |
| Burnley | 2 bajas | 8, entre ellas la de un lateral que venía convocado, que dieron cuatro fuentes (la web del club entre ellas) para el 19-dic | — |

Del Bolton, la investigación de este partido aún no había guardado nada a las 9:50 p. m. del 25-dic. El banco sabe que dos de sus habituales fueron baja hace una semana y que nadie ha vuelto a hablar de ellos.

## Procedencia: los nueve datos del punto 8.2

Medido sobre lo escrito en tres días (`provenance`): 850 datos de internet y 242 del parte del proveedor.

| Dato que pidió el dueño | Antes | Ahora |
|---|---|---|
| 1 · Fuente original | 100 % | Igual |
| 2 · Enlace o identificador | 100 % | Igual |
| 3 · Fecha y hora de publicación | Internet 99,5 %. El parte del proveedor no la trae: vale la hora de su respuesta | Igual |
| 4 · Fecha del acontecimiento | El partido al que se refiere, siempre. El día del hecho, en las noticias que lo dicen (IA-555) | Igual |
| 5 · Entidad o partido | Partido y equipo, 100 %. Jugador identificado: desde IA-553 (el 25-dic); en los datos anteriores solo el nombre | El banco lo identifica también en los anteriores |
| 6 · Nivel de confirmación | 100 % (IA-554) | Igual |
| 7 · Estado de vigencia | Solo «desactualizado» | Vigente, arrastrada, superada o caducada (arriba) |
| 8 · Derechos y permisos de uso | En el directorio de fuentes, no en el dato | **Copiados a cada dato nuevo de internet**: estado de la fuente en el directorio, si está firmada, qué se puede guardar, qué se puede mostrar, su autoridad para ese tipo de noticia y la versión del directorio |
| 9 · Última comprobación | Parte del proveedor: 87,6 % vuelto a ver. Internet: nunca (una página leída no se relee en 7 días) | La convocatoria oficial contra la que se comprobó cada baja por última vez |

El parte del proveedor no lleva copia de derechos: es dato de contrato. La copia de un dato de internet es la del momento en que se escribió y no decide nada; lo que se muestra pregunta siempre a la política vigente. Un dato escrito cuando el directorio no se pudo leer no lleva copia: nadie dijo nada y no se supone.

«Una noticia publicada después del partido no debe utilizarse»: ya se cumplía (0 datos leídos tras el inicio; auditoría de cada noche) y el banco lo repite en cada lectura.

## Duplicados e historial (8.3)

- **Duplicados.** El almacén ya no guarda dos veces la misma frase de la misma página. El banco junta lo que dicen varias páginas y varios partidos en una línea por jugador, con todas sus fuentes.
- **Historial.** De cada jugador: qué se dijo de él en cada partido, cuántas fuentes y qué hizo cada convocatoria. Ejemplo real: «12-dic baja (2 fuentes) → 12-dic no convocado → 19-dic baja (6) → 19-dic no convocado → 26-dic duda (1)». Cada dato guarda además su propio historial de certeza, como hasta ahora.
- **Noticias del equipo.** Las declaraciones, cambios de banquillo y fichajes de sus partidos de 14 días (las del lector de noticias, IA-555), de la más nueva a la más antigua.
- **Imágenes y textos de terceros.** El banco no guarda ni muestra ninguno: solo la frase propia de PrediGol, la fuente y el enlace, como el resto de noticias.

## Lo que se midió y no se construye

| Qué | Medido (26-dic-2026) | Decisión |
|---|---|---|
| Releer una página cuando su texto cambió | De las 913 páginas que una búsqueda posterior del mismo partido volvió a traer en 14 días, 3 de cada 10 llegaron con otro texto. En el laboratorio se leyeron las dos versiones de 97, de partidos ya jugados: el texto nuevo traía 67 bajas y 56 ya las tenía el partido por otra página; de las 11 nuevas, se cumplieron 3 de las 10 que se pudieron comprobar | No se relee. El laboratorio costó US$0,12 de su propio presupuesto |
| Copias de una misma noticia en dos medios | 131 de 5.820 páginas (2,3 %) son copia de la de otro medio en el mismo partido; 59 de 734 partidos tienen alguna | No se toca la regla de «Confirmado», que acierta el 98,4 %. Queda anotado que `bbc.co.uk` y `bbc.com` cuentan hoy como dos medios |

## Cómo se mira

```
python -m scripts.ia_team_bank show --team ID            el banco de un equipo para su próximo partido
python -m scripts.ia_team_bank show --fixture ID         el de los dos equipos de un partido, como estaba antes de su inicio
python -m scripts.ia_team_bank due --hours 72            las bajas arrastradas por confirmar en los próximos partidos
python -m scripts.ia_team_bank measure --days 35         la tabla de arriba, medida otra vez
python -m scripts.ia_team_bank provenance --days 7       lo que guarda cada dato de los nueve del punto 8.2
```

Solo lectura. `measure` lee todos los equipos de 60 días y tarda unos cuatro minutos mientras queden datos anteriores a IA-553, que identifica por el nombre.

## Lo que no hace

- No escribe nada, no busca y no llama a ningún modelo.
- No cambia la certeza de ninguna noticia, ninguna probabilidad y ningún pick.
- No llega al lector, a la crónica ni al paquete que leen los agentes: una prueba falla si algún módulo que sirve, decide o escribe lo importa.
- No identifica a un jugador cuando el nombre es ambiguo.

## Qué queda, y de quién es

| Qué | De quién | Cuándo |
|---|---|---|
| Enseñar al lector, en Noticias, «fue baja en el partido anterior y no hay noticia nueva» | Sí del dueño con muestra; después, contrato a UX | Con la muestra del 27-dic |
| Que la crónica lo cuente | Sí del dueño con la muestra 4 | 28-dic |
| Que un pick lo lea | Eje 7 | — |
| Buscar a propósito las bajas por confirmar | Cuesta búsquedas: propuesta con su coste dentro de los US$100 | Tras una semana de `due` medido |
