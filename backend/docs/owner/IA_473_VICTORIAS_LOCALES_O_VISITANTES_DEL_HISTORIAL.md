# IA-473 · «Ninguna victoria visitante» en los enfrentamientos: el historial no dice dónde se ganó

*Intelligence, 17-dic-2026. Sale de leer, contra sus datos, las frases de 14 días de crónicas de lectores que cuentan victorias locales o visitantes. Es un control común: vale para la crónica de lectores y para la v4.*

## Qué pasaba

El historial de enfrentamientos cuenta las victorias de cada **equipo**: las del local de hoy y las del visitante de hoy. No dice dónde se jugó cada partido. El modelo leía las «victorias del visitante» (0) como «ninguna victoria visitante» y escribía frases como estas:

- «Pisa ha ganado los cuatro últimos enfrentamientos con Sampdoria, sin empates ni victorias visitantes.» Uno de ellos fue un 1-0 del Pisa en el campo del Sampdoria: una victoria visitante.
- «Shakhtar ha ganado cinco de los ocho últimos enfrentamientos con Kryvbas, con tres empates y ninguna victoria visitante.» El Shakhtar ganó 3-2 en el campo del Kryvbas hace 7 meses.
- «El Sundowns recibe al Sekhukhune United en su campo, con el antecedente de siete victorias locales en los ocho enfrentamientos entre ambos.» Dos de las tres victorias que la historia sitúa fueron fuera.
- «Al-Nassr ganó los ocho últimos enfrentamientos con Al-Fayha, sin empates ni victorias locales.» Dos de ellos los ganó en casa.

## Qué hace

- «Ninguna victoria visitante», «sin victorias locales», «siete victorias locales» y, en inglés, "no away wins" o "seven home wins" dichos de los enfrentamientos se juzgan con los enfrentamientos de la historia, que dicen dónde se jugó cada uno.
- Si la frase cita el historial, todos sus enfrentamientos tienen que estar en la historia con su campo y dar esa cuenta. Si no los hay, se rechaza: ningún dato dice dónde se ganaron. Si la frase solo cita algunos enfrentamientos, se cuentan esos.
- Se quedan:
  - una victoria visitante o local de un solo partido, que juzga IA-471;
  - lo que no son enfrentamientos («sin victorias como visitante en sus últimos cinco partidos»);
  - «ninguna victoria visitante de Vasas» o "no away wins for the visitors", dicho de un equipo que no ganó ninguno: es cierto.
- Como cualquier rechazo, el modelo recibe el motivo y escribe la crónica otra vez. Si tampoco sale, se quita la frase.

## Medido

- **En las crónicas guardadas del 3 al 17-dic** (solo lectura, con sus datos reconstruidos a la hora de cada una; 2.005 crónicas de lectores y 65 de la v4 en sombra): comparé el control completo de las 2.652 frases que leen estos controles, con la rama de IA-470 (#911) y con esta. Cambian 16, todas de pasar a rechazada, de 11 partidos, y ninguna al revés.
- Las leí todas contra los enfrentamientos de su historia. En 10 de los 11 partidos, alguno de los enfrentamientos que la historia sitúa contradice la frase: el 1-0 del Pisa en el campo del Sampdoria, el 3-2 del Shakhtar en el del Kryvbas, el 4-0 del Midtjylland en el del Silkeborg… En el otro, Al Kholood – Al-Hilal («sin victorias locales» en cinco enfrentamientos), la historia solo sitúa uno, así que ningún dato lo dice.
- La primera versión leía el dígito de un marcador como una cuenta («a 3-0 home win» como «0 victorias locales») y rechazaba 25 frases ciertas de un solo partido. También rechazaba 6 frases como "no away wins for the visitors", dichas de un visitante que no ganó ninguno. Las dos cosas se corrigieron antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Va encima de #911.
