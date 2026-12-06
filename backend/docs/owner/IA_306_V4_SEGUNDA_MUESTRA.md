# IA-306 · Lo que enseñó la segunda muestra de la v4 (6-dic-2026)

La segunda muestra de la crónica v4 se hizo con el código desplegado con IA-301, en el espacio LAB y con el presupuesto de investigación. Aceptó 48 de 50 partidos, sin inválidas. Al leer las seis crónicas que se preparan para el dueño aparecieron estos defectos. La distancia contada al revés ya la corrige IA-305.

| Defecto | Ejemplo | Qué cambia | ¿Afecta a la v3 de lectores? |
| --- | --- | --- | --- |
| Un cara a cara lejano dicho en meses | «el último enfrentamiento fue hace 84 meses» | A partir de 24 meses se cuenta en años enteros: «hace 7 años», «hace más de 2 años». La comprobación de cifras admite esos años y nada más | Sí: 63 de 354 crónicas v3 de 48 h lo decían en meses |
| «También no» | «Le Mans también no cuenta con D. Sidibe» | Se escribe «tampoco» | Sí: 1 de 354 |
| Coma decimal al final de una frase | «marcó 2.17.» | La coma decimal que añadió IA-301 se aplica también al final de una frase, y ahora también en la v3 | Sí: 3 de 354 con punto decimal |
| Una baja confirmada contada como rumor | «Varias bajas son solo rumor sin confirmar, entre ellas… Hojlund», cuando el proveedor da a Hojlund de baja | En la v4, una frase que habla de rumores no puede nombrar a un jugador que el proveedor da de baja | No se mide en la v3 |
| Una frase que remite al texto | «…son los puntos a seguir, según se ha descrito arriba» | Se rechaza como las frases que hablan de los datos (IA-301) | No: 0 de 354 |
| Repetición | «El Tranmere juega por el ascenso…» después de decirlo en la frase anterior | Regla nueva en el texto de la v4: cada hecho se cuenta una vez | — |

El glosario que reciben las dos versiones explica ahora la dirección de cada distancia: `gap_up` son los puntos que le faltan para subir a la zona de arriba y `gap_down`, el margen sobre la zona de abajo.

Ninguno de estos cambios toca las puertas de publicación de la v4: sigue sin llegar a los lectores hasta superar sus umbrales y que el dueño revise la muestra. Los cambios de la v3 solo arreglan la forma de las frases; ningún dato cambia.

## IA-311 · «ppg» (tercera muestra, 6-dic-2026)

La tercera muestra, con el código de `main` medido en el LAB, decía «Plaza Amador llega con cinco victorias en sus últimos seis partidos, con un ppg de 2,5». «ppg» es el nombre del parámetro, no una palabra para el lector. En la v3 de lectores pasó en 2 de 658 crónicas en 7 días. Ahora la comprobación común lo trata como un código del sistema: la frase se pide de nuevo o se quita, y el lector lee «puntos por partido».
