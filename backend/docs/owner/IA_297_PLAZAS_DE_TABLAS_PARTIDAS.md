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
