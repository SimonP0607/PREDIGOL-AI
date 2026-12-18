# IA-310 · La crónica de lectores recorta un párrafo largo en lugar de perderse (6-dic-2026)

**Qué pasaba.** Cada párrafo de la crónica tiene un número máximo de frases. Cuando el modelo escribía una de más, la crónica v3 se rechazaba entera y el partido se quedaba sin crónica. La v4 ya recortaba ese párrafo a sus primeras frases desde IA-291.

**Medido (solo lectura, 48 h hasta el 6-dic a las 11:00 UTC).** De 40 crónicas v3 rechazadas, 17 tenían un párrafo con frases de más, y en 6 era el único fallo. Esos seis partidos no tuvieron crónica.

**Qué cambia.** La v3 hace lo mismo que la v4:

- conserva las primeras frases del párrafo hasta su límite, igual en los dos idiomas;
- no reescribe nada: cada frase se queda como se escribió o se quita;
- lo que queda vuelve a pasar todas las comprobaciones;
- si hubiera que quitar más de una frase de cada tres, la crónica se sigue rechazando.

**Lo que no cambia.** Las comprobaciones de veracidad y el presupuesto de lectores.

**Pendiente de decidir.** Otras 7 de las 40 crónicas rechazadas tenían un único fallo: el párrafo de riesgos vacío, aunque había bajas, una racha sin ganar o noticias sin confirmar que contar. Aceptar una crónica sin ese párrafo cambiaría lo que se exige a una crónica completa, así que queda propuesto, no hecho.
