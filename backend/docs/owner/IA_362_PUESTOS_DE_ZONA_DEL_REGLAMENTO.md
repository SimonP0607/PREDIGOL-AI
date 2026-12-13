# IA-362 e IA-363 · Las zonas de la tabla, con los puestos de esta temporada

**Estado (13-dic): probado en local; PR #832. Se despliega con su cadena antes de anunciar otra ventana de plazas.**

## Qué pasó

En la ventana de `FBI_CONTEXT_PLACES` del 13-dic (10:42–11:08 UTC) leí a mano las frases de plaza exacta de las primeras crónicas de lectores. Una era falsa: «SKN ST. Polten es 13.º en la tabla, con 3 puntos de margen sobre los puestos de descenso directo». El margen real era de 7 puntos. Por la regla anunciada, el interruptor volvió a `shadow`.

**Por qué.** El proveedor marca como descenso el 14.º, el 15.º y el 16.º de la 2. Liga de Austria. Desde la temporada 2026-27 bajan solo dos: las cuatro Regionalligen juegan dos eliminatorias por dos plazas, así que «en principio hay dos descensos deportivos».

Fuentes, leídas el 13-dic:

- Wikipedia en alemán, «2. Liga (Österreich)», que cita el reglamento de la liga del 1-ene-2026.
- sportsbusiness.at, «ÖFB reformiert Aufstiegssystem zur 2. Liga».

**No lo trajo el interruptor.** Con `shadow`, la misma frase decía «con 3 puntos de margen sobre la zona de descenso», igual de falsa. El error está en la tabla del proveedor.

## Qué hace ahora

Hay una lista con fuente y fecha, por liga y temporada (`ZONE_PLACES`), con el número de puestos que tiene una zona cuando el proveedor marca más. Las palabras de la zona se quedan solo en esos puestos, contados desde su extremo de la tabla (el descenso, desde abajo), y se quitan de los demás (`with_zone_places`). En la 2. Liga de Austria:

- el 14.º ya no está «en zona de descenso»;
- la distancia al descenso se cuenta hasta el 15.º;
- el 15.º y el 16.º siguen en descenso.

Solo se quitan puestos, nunca se añaden. Lo demás de la tabla no cambia.

## Comprobado

- **En local:** pruebas unitarias con la tabla real del proveedor (13-dic): St. Pölten pasa de 3 a 7 puntos de margen, el 14.º queda sin zona y a 4 puntos del descenso, y el ascenso no cambia. Una zona marcada en tantos puestos o menos se lee como está. Las pruebas de IA-358 siguen aprobadas.
- **Revisión de otras ligas:** ver IA-363, abajo.

## IA-363 · Revisión de todas las zonas antes de otra ventana

Revisé las zonas de **todas las ligas con partidos en los cinco días de la medición del 13-dic** (528 frases de tabla escritas con las plazas encendidas en el propio proceso; nada se publicó). Comparé cada zona con las reglas de 2026-27 y, para las plazas internacionales, con el reparto de 2027-28, que es el que se juega esta temporada. Fuentes leídas el 13-dic.

**La regla de las plazas internacionales en Europa.** La UEFA ya publicó el acceso a la Champions de 2027-28 con la clasificación de federaciones de 2026: Inglaterra 1.ª, Italia 2.ª, España 3.ª, Alemania 4.ª, Francia 5.ª, Portugal 6.ª, Países Bajos 7.º, Bélgica 8.ª, Turquía 9.ª, Noruega 14.ª, Croacia 20.ª, Ucrania 23.ª (Wikipedia, «2027–28 UEFA Champions League»). Para la Europa League y la Conference League usé las reglas de 2026-27 (Wikipedia, sus páginas de 2026-27); la federación neerlandesa también las da por buenas para 2027-28, «a reserva de la lista definitiva de la UEFA».

### Lo que coincide con el proveedor (no cambia nada)

- **Plazas internacionales:** Inglaterra, Italia, España, Alemania, Francia, Portugal, Bélgica (sin play-offs desde 2026-27: Sporza, 28-jul-2026), Turquía (Wikipedia, «2026–27 Süper Lig»), Países Bajos (reglamento del play-off europeo 2026-27 de la KNVB: 1.º fase liga, 2.º previa de Champions, 3.º previa de Europa League, del 4.º al 7.º play-off por la Conference), Noruega y Ucrania. Serie A femenina, tres plazas de Champions (reglas de la UEFA de 2026-27).
- **Ascenso y descenso, leídos en una fuente ese día o en esta revisión:** Bélgica (primera y segunda), J1 (descenso), Turquía (segunda), National League South, WSL, Serie A femenina (12 equipos, baja el 12.º: FIGC C.U. 243/A), Frauen-Bundesliga (14 equipos, bajan los dos últimos, sin promoción: DFB, 21-ago-2026), Championship, League One y League Two, Eredivisie, ascenso de la segunda de Egipto (los tres primeros) y de la Division 1 de EAU (los dos primeros).
- **Coherentes con la liga de abajo y con su formato de siempre, sin fuente leída ese día:** Premier League, LaLiga, Serie A y Bundesliga tienen su reglamento codificado (IA-072); Ligue 1 y Ligue 2, 2. Bundesliga y 3. Liga, Serie B, Segunda, Primeira Liga y Liga Portugal 2, Ekstraklasa, NB I, Eliteserien, Championship y League One de Escocia, National League, y el descenso de las ligas saudí, de EAU y tailandesa. En cada par, los puestos de descenso de una liga son los de ascenso de la de abajo en las tablas del propio proveedor.

### Lo que deja de contarse (`WITHHELD_ZONES`)

El código no inventa puestos: si al proveedor le faltan, o nombra otra competición puesto a puesto, o ninguna fuente confirma sus puestos, esa zona no se cuenta. Ni la zona, ni la distancia a ella, ni la pelea por ella.

| Liga | Zona | Por qué |
| --- | --- | --- |
| J1 (Japón) | plazas internacionales | El 4.º y el 5.º también van a la Liga de Campeones de la AFC, a su fase previa (J.League, 20-ago-2026). El proveedor marca solo hasta el 3.º. |
| HNL (Croacia) | plazas internacionales | El proveedor copia lo que pasó en 2025-26, cuando el campeón ganó también la copa. En 2027-28 el 2.º y el 3.º van a la Conference, y la plaza de Europa League es del campeón de copa (la final es en mayo). La medición decía «Hajduk Split es 2.º, en puestos de Europa League» y «Osijek es 4.º, en puestos de Conference League». **Con `shadow`, el 4.º salía «en plazas internacionales», y eso también es falso.** |
| LigaPro (Ecuador) | plazas internacionales | Independiente del Valle ganó la liga y la copa. La cuarta plaza de Libertadores pasó a Universidad Católica, finalista de copa (Teleamazonas, 11-dic). La medición decía «LDU de Quito es 4.º, en puestos de Copa Libertadores», pero el 4.º va a la Sudamericana. |
| Thai League 1, Pro League de EAU | plazas internacionales | El proveedor pone el reparto de la AFC de 2026-27. Para 2027-28 la AFC les dio más plazas (Asharq Al-Awsat, abr-2026; WAM), y ninguna fuente leída dice qué puestos las toman. |
| Pro League (Arabia Saudí) | plazas internacionales | El 7.º y el 8.º van a la Liga de Campeones del Golfo (Arab News, 12-ago-2026). El proveedor marca solo el 7.º, así que la distancia desde abajo se cortaba en él. |
| Segunda de Egipto | descenso | Bajan cuatro y el proveedor pone tres (Vetogate, 25-jul-2026). La medición decía «El Dakhleya es 16.º, con 2 puntos de margen sobre los puestos de descenso directo», pero el 17.º ya baja. |
| Division 1 (EAU) | descenso | Ninguna fuente leída dice cuántos bajan en 2026-27. En 2025-26 bajaron dos y en 2021-22 ninguno. |
| Premier League de Ucrania | descenso | Ninguna fuente leída da el formato de 2026-27. El reglamento de la UAF de julio no se pudo abrir, y la prensa sobre él solo trata los extranjeros. |

### Lo que se corrige de otra manera

- **Eerste Divisie (`ZONE_PLACES`):** solo los dos ascensos directos conservan sus palabras. El play-off lo juegan los cuatro campeones de periodo y los dos mejores clasificados sin título de periodo (ningún equipo Jong); no es del 3.º al 8.º. La medición decía «Emmen es 7.º, en puestos de playoff de ascenso».
- **Puestos que el proveedor no nombra (código, `NAMED_ABROAD`):** desde un puesto internacional cuya competición el proveedor no nombra («Qualifying», «Play-offs»), ya no se cuenta la distancia a uno que sí nombra. Ese puesto puede llevar a la misma competición. La medición decía «Lyon es 4.º, en plazas internacionales, a 1 punto de los puestos de Champions League», y el 4.º de la Ligue 1 va a la previa de la Champions. Ahora dice «Lyon es 4.º, en plazas internacionales». Con `shadow` no cambia nada.

### Comprobado

- **En local:** pruebas con las tablas reales del 13-dic de la Eerste Divisie, la HNL, la J1 y la segunda de Egipto, y del caso de Lyon. Pasan 440 pruebas de tabla, zonas, plazas, movimientos y crónica; ruff y mypy, limpios.
- **Para backend (no es de esta pieza):** el proveedor llama «East Bengal II» al primer equipo de East Bengal en la Superliga india de 2025-26 y 2026-27 (otro identificador, 21137), y «ATK Mohun Bagan» a Mohun Bagan Super Giant. Las crónicas de lectores usan esos nombres.

### Lo que falta

Desplegar #832 y volver a medir con el paquete desplegado, incluidos los partidos que empezaron hace menos de dos horas, cuya crónica sigue a la vista. Después anunciaré una ventana nueva con al menos una hora de aviso, y se volverá a `shadow` ante una sola clasificación falsa.

## Corrección antes de desplegar (13-dic, 14:30 UTC)

Antes de anunciar la ventana medí, en solo lectura, el código ya fusionado (#832) sobre los partidos de los cinco días siguientes. En la Eerste Divisie salía «Emmen es 7.º en la tabla, a 4 puntos de los puestos de playoff de ascenso»: las palabras de playoff se habían quedado en el 4.º y los dos ascensos directos las habían perdido.

**Por qué.** El paquete recibe las filas de la tabla en el orden en que las da la base de datos, y `with_zone_places` contaba los puestos de la zona en ese orden en vez de por el puesto de cada fila. Las pruebas usaban tablas ya ordenadas, así que no lo vieron.

**Qué cambia.** Los puestos se cuentan por el puesto de cada fila, y la tabla conserva su orden. Hay una prueba nueva que baraja la tabla 20 veces: la Eerste Divisie conserva solo sus dos ascensos directos y la 2. Liga austriaca, su 15.º y su 16.º. Sin la corrección, esa prueba falla.

**Efecto.** El código con el fallo se despliega antes que la corrección, porque su cadena ya estaba en marcha y esperando al temporizador de almacenamiento. La 2. Liga no juega hasta 2027. Los partidos de la Eerste Divisie de los próximos días aún no tienen crónica (la primera es para el 14-dic a las 19:00 UTC), pero su lectura puede llevar esa distancia equivocada hasta que se despliegue la corrección.
