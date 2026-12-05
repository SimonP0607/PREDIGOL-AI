# IA-298 · Crónica v4: cada noticia en su párrafo y un intento propio para la forma (5-dic-2026)

**Medido antes (LAB, presupuesto de investigación, nunca el de lectores).** 50 partidos reales con el código desplegado (IA-291 e IA-292) y
el reintento de forma tal como lo hace el job: 84 % de crónicas aceptadas (15 limpias y 27 salvadas), 0 inválidas y 8 rechazadas.
Coste US$ 0,145 del espacio LAB.

**Por qué se rechazaban las 8.** Casi todas por noticias fuera de su sitio: rumores o informaciones contradictorias contadas en «prensa» o
en «bajas» (solo «riesgos» puede contarlas, y diciendo lo que son), y un cierre que se apoyaba en noticias. La v4 pedía en «prensa» las
noticias «que no son de bajas», sin recordar su estado, y eso chocaba con la regla de la v3 para noticias. Además, una respuesta rechazada
por su forma gastaba la segunda oportunidad de corregir su contenido.

**Qué cambia.**

- Las instrucciones de cada párrafo dicen la regla donde se aplica: «prensa» y «bajas» solo con noticias CONFIRMED o PROBABLE; los
  rumores y las contradicciones solo en «riesgos», llamados por su nombre; el cierre cita solo códigos de hechos, nunca una noticia.
- El reintento de forma (IA-292) es una llamada más: una respuesta mal formada sigue teniendo su segunda oportunidad de contenido
  (como mucho tres llamadas). La v3 no cambia.
- Ninguna comprobación se relaja: los umbrales para lectores siguen siendo ≥ 90 % aceptadas y ≤ 3 % inválidas.

**Siguiente paso.** Repetir la validación de 50 partidos en el LAB con este código; la v4 no se publica hasta superar los umbrales.
