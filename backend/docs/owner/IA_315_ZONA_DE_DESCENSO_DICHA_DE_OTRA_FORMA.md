# IA-315 · La zona de descenso dicha con otras palabras y el playoff de permanencia (6-dic-2026)

**Qué pasaba.** IA-304 exige que «en zona de descenso» se diga solo de un equipo que un dato citado pone ahí. Pero las crónicas decían lo mismo con otras palabras, y eso no se comprobaba:

- «Mumbai City juega para salir de la zona de descenso», de un equipo que está un punto **por encima** (cuarta muestra v4, LAB).
- «Celta Vigo, luchando por salir de la zona de descenso», un punto por encima.
- «Mainz 05, que ocupa un puesto de descenso», seis por encima.
- «Brøndby y Odense ... jugando por una plaza en el play-off de permanencia», de equipos cuyo dato dice que juegan por el playoff de arriba.

Además, la regla de IA-304 rechazaba frases verdaderas:

- «Hannover 96 sit in the relegation zone's reach», de un equipo seis puntos por encima.
- «Hatta SC está en zona de descenso y Al-Ittihad Kalba, tres puntos por encima, así que ambos juegan para evitar el descenso».

**Medido (solo lectura, crónicas v3 de lectores de 72 h hasta el 6-dic a las 17:45 UTC).** Revisé con la regla nueva y con la de `main` cada frase de las 332 crónicas que hablan de descenso (9.600 frases):

| Cambio | Frases | Revisión a mano contra los datos de la tabla |
| --- | --- | --- |
| La regla nueva rechaza y la de `main` no | 18 | Las 18 son falsas: el equipo está por encima de la zona, o el dato no nombra ningún playoff de permanencia |
| La regla de `main` rechazaba y la nueva no | 14 | Las 14 son verdaderas: «in the relegation zone's reach» de un equipo por encima, o «ambos juegan para evitar el descenso» |

**Qué cambia.**

- Ponen a un equipo **dentro** de la zona, y por eso necesitan un dato citado que lo ponga ahí, también estas expresiones:
  - en español: «salir de», «escapar de», «abandonar la zona de descenso», «dentro de la zona de descenso», «ocupa un puesto / la posición / la plaza de descenso»;
  - en inglés: «climb / get out of the relegation zone», «inside the relegation zone», «occupy a relegation place».
- Un **playoff de permanencia** («playoff / promoción de permanencia o de descenso», «relegation play-off») solo se cuenta si un dato citado lo nombra (`relegation_playoff`, de las plazas de stakes-v6).
- «in the relegation zone's ...» deja de leerse como «dentro de la zona».
- «ambos» / «both» solo cuenta cuando va justo antes de las palabras de la zona («con ambos equipos en la zona de descenso»). Ya no cuenta cuando habla de otra cosa en la misma frase.

**Lo que no cambia.** Las frases que dicen «para no caer en la zona» o «alejarse del descenso» no se tocan. Las demás comprobaciones tampoco cambian. Afecta a la crónica de lectores (v3) y a la v4, que comparten la comprobación. Una frase rechazada se quita de la crónica (IA-264) o se pide otra vez; nunca se reescribe.
