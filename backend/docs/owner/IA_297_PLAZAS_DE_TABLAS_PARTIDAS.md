# IA-297 · Plazas de stakes-v6: tablas partidas y playoffs (5-dic-2026)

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

**Qué no cambia.** stakes-v5, que la lectura usa mientras `FBI_CONTEXT_PLACES` no está en `on`, queda igual. La v6 solo se lee en sombra.

**Siguiente paso.** Tras desplegar, repetir la revisión de las ligas principales (`placesreview2.py`); si no hay ninguna plaza falsa,
`FBI_CONTEXT_PLACES` puede pasar a `on` en una ventana, con su comprobación.
