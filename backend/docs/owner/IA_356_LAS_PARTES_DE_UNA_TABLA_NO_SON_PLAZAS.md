# IA-356 · Las partes de una liga que se parte no son plazas (13-dic-2026)

Corrección de lo que ya veían los lectores. Va sola, encima de `main` (IA-347 a IA-350 ya fusionados), para desplegarse antes que los lotes de crónicas que esperan (IA-351 a IA-355), que se rebasarán encima.

## Qué encontré

Al revisar a mano las frases de tabla de los próximos cinco días (la puerta de IA-351) y después las crónicas de lectores ya publicadas de doce ligas (5 a 12-dic-2026), aparecieron cinco ligas cuyas palabras del proveedor se leían mal. Ejemplos publicados:

- **Chequia** (la liga se parte en tres tras la jornada 30: del 1.º al 6.º juegan por el título, del 7.º al 10.º entre ellos y del 11.º al 16.º por quedarse; solo el 16.º baja directo): «Hradec Králové es 11.º en la tabla, dentro de la zona de descenso», «Pardubice ocupa el 12.º puesto, en zona de descenso», «Artis es 13.º en la tabla, dentro de la zona de descenso».
- **Grecia y Bulgaria** (del 5.º al 8.º juegan un grupo por una plaza en Europa como mucho; del 9.º al 14.º, un grupo por la permanencia): «Kalamata es octavo, en las plazas internacionales, con un punto de margen sobre la zona de descenso», «Aris llega sexto, en plaza de competición europea», «Spartak Varna ocupa la séptima posición, en la zona de plazas internacionales».
- **Polonia y Hungría** (la Ekstraklasa juega 34 jornadas y la NB I 33, sin nada después; lo comprobé en la Wikipedia de la Ekstraklasa 2026-27 y en el calendario de la NB I): «Pogoń Szczecin ... pelea por una plaza de playoff», «Ferencvarosi TC ... juega por una plaza de playoff», «Gyori ETO FC ... aspira a la fase de playoff». El proveedor pone «Play-offs» al 4.º y 5.º de Polonia y del 1.º al 3.º de Hungría sin decir para qué.

La causa estaba en cómo se leía la tabla, no en el modelo: la regla de las tablas partidas (IA-297, IA-299, IA-309) solo conocía tablas partidas en dos, y no reconocía el grupo del medio («Conference League Group», «Placement Matches»).

## Qué cambia

- **Una tabla partida en tres es una tabla partida** (Chequia). Como en Dinamarca y Suiza: el líder conserva el título y del resto no se deduce zona ni distancia.
- **El grupo de la propia liga por una plaza fuera es una parte de la tabla partida** (Grecia, Bulgaria). No es «plaza internacional». La crónica de tabla con plazas (v6, apagada para los lectores) sigue diciendo lo que ya decía desde IA-302: «puestos de playoff por una plaza internacional».
- **La distancia a una parte no es distancia a una zona.** No se dice «a un punto de la zona de descenso» cuando lo de abajo es el grupo por la permanencia.
- **Unos «Play-offs» sin más en una liga que baja equipos y no se parte no dicen nada** (Polonia, Hungría). Mejor no decir nada que decir algo falso.
- El 7.º al 10.º de la temporada regular de Ecuador («Placement Group»), ya terminada, se lee igual que el resto de su tabla partida.

## Lo que no cambia

- La Eredivisie, que no se parte, se lee como antes. Lo mismo el resto de las 230 tablas activas: de 2.763 equipos leídos, cambian 56, todos de esas seis tablas.
- Ni interruptores, ni contratos con UX, ni la instrucción de la crónica.

## Efecto en producción

Las crónicas de los partidos de esas ligas se escriben de nuevo con los datos corregidos cuando cambie su lectura, porque una crónica solo se muestra con la lectura con la que se escribió. Son como mucho 38 partidos en los próximos 30 días (Grecia 18, Hungría 9, Polonia 6, Chequia 5; Bulgaria está en parón), a unos US$0,005 cada uno: menos de US$0,20 del presupuesto de lectores (US$30 al mes; gastado US$7,64 al 13-dic).

## Cómo se probó

- Pruebas nuevas con las tablas reales del 12-dic (Chequia, Grecia, Bulgaria, Polonia, Hungría, Ecuador): ningún 11.º checo en descenso, ningún 5.º a 8.º griego o búlgaro en plazas internacionales ni a distancia de la zona de descenso, ningún «playoff» en Polonia o Hungría. Siguen igual Dinamarca, la Serie A (su 6.º «Play-offs» es una plaza en Europa), la ronda eliminatoria de la Champions y una segunda división con «Play-offs» de ascenso.
- Lectura de todas las tablas activas con la regla desplegada y con la nueva: los 56 cambios, uno a uno (informe en la carpeta de la sesión).
