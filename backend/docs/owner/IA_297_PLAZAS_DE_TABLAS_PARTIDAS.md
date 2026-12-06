# IA-297 e IA-299 · Plazas: tablas partidas y playoffs (5-dic-2026)

**Qué pasaba.** Antes de encender `FBI_CONTEXT_PLACES`, la revisión de la v6 desplegada (IA-289 e IA-293) leyó, liga por liga, la plaza que
da a cada puesto. Cuatro lecturas decían algo falso:

| Tabla | Palabras del proveedor | v6 decía | Ahora |
| --- | --- | --- | --- |
| Escocia, 2.º a 6.º | «Promotion - Premiership (Championship Group)» | plaza continental | sin plaza, presión desconocida |
| Escocia, 7.º a 12.º | «Premiership (Relegation Group)» | descenso | sin plaza, presión desconocida |
| Eredivisie y Portugal, 16.º | «Eredivisie (Relegation)» | descenso | `relegation_playoff` |
| Championship, 3.º a 8.º | «Promotion - Championship (Play Offs: …)» | ascenso | `playoff` |
| Eredivisie, 4.º a 7.º | «Promotion - Eredivisie (Conference League - Play Offs)» | Conference League | `playoff` |

**Por qué.** La mitad de una tabla que se parte dice en qué grupo juega un equipo después del corte, no qué plaza alcanza: en Escocia solo
baja el 12.º y las plazas europeas dependen también de la copa. No se dice nada antes que algo falso. Un playoff no es la plaza a la que lleva.

**Qué no cambia en la v6.** La v6 solo se lee en sombra. (IA-299, abajo, corrige lo mismo en stakes-v5.)

**Siguiente paso.** Tras desplegar, repetir la revisión de las ligas principales (`placesreview2.py`); si no hay ninguna plaza falsa,
`FBI_CONTEXT_PLACES` puede pasar a `on` en una ventana, con su comprobación.

## IA-299 · Lo mismo en lo que lee el lector (stakes-v5)

La revisión mostró que el error de las tablas partidas no se limitaba a la sombra. Las crónicas de lectores del 5-dic decían cosas falsas:

- «Aberdeen está en zona de descenso» (8.º de 12).
- «Motherwell, séptimo, en zona de descenso».
- «Dundee Utd ocupa una plaza internacional» (6.º).
- «Celtic, a 20 puntos de la zona de descenso».

Esas palabras del proveedor aparecen en 13 ligas seguidas: Austria, Bulgaria, Chipre, Ecuador, Egipto, Grecia, Israel, Rumanía, Escocia, Serbia, Eslovaquia y Corea del Sur.

**Ahora:** en esas tablas solo el líder conserva su zona («title»). Para los demás, zona y presión quedan desconocidas, y no se dan distancias a la otra mitad. La crónica cuenta su puesto y sus puntos, no una lucha inventada. En las demás tablas, stakes-v5 no cambia.

## IA-302 · El grupo de la propia liga por una plaza europea

Se revisaron los cupos en producción después de IA-297 y quedaba un residuo. Del 5.º al 8.º de Grecia aparecen como «Promotion - Super League (Conference League Group)»: juegan un grupo de su liga por **una** plaza de la Conference League. La v6 les daba `uecl` a los cuatro. Ahora les da `playoff`, igual que al playoff de la Eredivisie para esa misma plaza. La fase de grupos de una competición europea («Promotion - Europa League (Group Stage)») conserva su plaza.

## IA-303 · Auditoría de 25 ligas antes de encender

La revisión de las 25 ligas con más partidos en tres días (164 partidos) encontró dos lecturas más:

- En la Eerste Divisie, del 3.º al 8.º, y en el 3.º de Liga Portugal 2 aparece «Promotion - X (Promotion)», junto al «Promotion - X» directo del 1.º y el 2.º. Juegan el playoff de ascenso, no suben directamente: ahora es `playoff`. Si en la tabla no hay un ascenso directo al lado, la lectura no cambia.
- El 16.º y el 17.º de la Serie B («Serie B (Play Out)») no tenían plaza. Ahora es `relegation_playoff`.

## IA-309 · Dinamarca, Suiza y Finlandia (6-dic-2026)

Estas tres ligas nombran las dos mitades de su tabla partida de otra forma: «Play-offs» del 1.º al 6.º y «Relegation Playoffs» del 7.º al 12.º. La lectura del lector no las reconocía como tabla partida. Por eso las crónicas de la Superliga danesa del 6-dic decían «Aarhus (7.º) y Randers (10.º), ambos en zona de descenso» y «Horsens, octavo, en zona de descenso».

Ahora una tabla en la que todos los equipos están en una de esas dos mitades se trata como las de Escocia: solo el líder conserva su título y para los demás no se infiere zona ni distancia. El 6.º de la Serie A («Play-offs») no cambia, porque su tabla tiene otras zonas y equipos sin ninguna.

## IA-312 · Los filiales no suben (6-dic-2026)

La tercera muestra v4 decía «Benfica B juega por el ascenso». Un filial no puede subir a la liga de su primer equipo. Las palabras de la tabla («Promotion - Liga Portugal») hablan del puesto, no del equipo que lo ocupa.

En los paquetes de 3 días, seis filiales leían «ascenso»:

- Sporting CP B, 1.º y «en zona de ascenso»;
- Benfica B;
- Jong Ajax, Jong AZ y Jong PSV en la Eerste Divisie;
- KAA Gent II en Bélgica.

Ahora, a un equipo cuyo nombre lo marca como filial («B», «II», «Jong», «U21», «U23», «Reserves») no se le cuenta la zona de ascenso, ni la distancia a ella, ni la lucha por el ascenso. La lucha por no descender se le cuenta como a cualquiera. «Willem II» es un club, no un filial, y queda fuera de esta regla.

**Límite conocido.** En una tercera división, un filial sí puede subir a segunda si su primer equipo está en primera. Ahí la regla deja de decir algo cierto, pero nunca dice algo falso. Saber en qué liga juega cada primer equipo exigiría un dato que hoy no está en la tabla.
