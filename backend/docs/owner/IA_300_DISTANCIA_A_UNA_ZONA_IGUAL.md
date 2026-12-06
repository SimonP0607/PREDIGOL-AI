# IA-300 · La distancia a una zona del mismo tipo no se cuenta (6-dic-2026)

**Qué pasaba.** En 48 h, 34 de 314 crónicas v3 de lectores decían a la vez «en zona de descenso» y «por encima de la zona de descenso». Ese recuento es un techo: en algunas, cada frase habla de un equipo distinto. En otras era el mismo equipo, por ejemplo: «Dinamo Makhachkala es 13.º, en zona de descenso» y «Dinamo Makhachkala es 13.º, a cinco puntos por encima de la zona de descenso».

**Por qué.** El 13.º juega la promoción de permanencia, y la distancia que medía el dato iba hasta el descenso directo. stakes-v5 llama «descenso» a las dos zonas, así que la frase parecía contradecirse. Lo mismo pasa entre la Champions League y la Europa League, porque v5 llama «europa» a las dos.

**Ahora.** Si la zona vecina es del mismo tipo que la del equipo, la lectura no da esa distancia. Hay una excepción: cuando stakes-v6 está encendido y nombra dos plazas distintas (`relegation_playoff` y `relegation`, `ucl` y `uel`), la distancia sí se da con su plaza. Un equipo fuera de cualquier zona sigue teniendo su distancia a la zona de descenso.

**Qué no cambia.** Las zonas, la presión y los demás datos de la tabla.
