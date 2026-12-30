# IA-633 · El idioma de cada medio en una noticia

Petición de UX del 28-dic-2026: que «Leer en…», debajo de una noticia general, lleve primero a un medio en el idioma del lector. Una noticia general la cuentan páginas en muchos idiomas, y la página solo sabía cómo se llama cada medio.

## Qué cambia

Cada artículo de una noticia dice su idioma en `sources[].lang` («es», «en», «pt»), en la portada de Noticias, en la página de una noticia, en el buscador y en las noticias de un partido. Es el contrato C-06, que pasa a **1.3.0**: un campo nuevo, opcional. Lo que ya se leía no cambia.

| Qué lo dice, en este orden | Ejemplo |
|---|---|
| 1. Lo que se guardó con el artículo | Un artículo que llegó por la lista de un medio trae su idioma |
| 2. Su dirección, cuando un paso es un idioma y nada más | `goal.com/es/…`, `marca.com/en/…`, `en.as.com` |
| 3. El único idioma de su medio en el directorio de fuentes | `colombia.as.com` → español; `bbc.com` → inglés |

Cuando ninguna de las tres lo dice, el campo no viene. **No se adivina:** un idioma equivocado mandaría al lector a una página que no puede leer.

- En la dirección solo valen ocho idiomas cuyo código no es también el de un país con otro idioma: «ar» es árabe y Argentina, «co» es corso y Colombia, y esos no cuentan.
- El directorio dice un solo idioma de 1.767 de sus 1.990 medios. De los que escriben en varios (`fifa.com`), ninguno.
- Una redacción que escribe en otro idioma que su casa, dentro de la dirección de la casa, se dice a mano: ESPN Deportes.

## Qué no cambia

- **No se guarda nada nuevo.** Los artículos que encuentra una búsqueda siguen guardándose sin idioma. Dos artículos con idioma se juntan en una historia con otra regla que dos sin él, así que guardarlo en todos cambiaría qué historias hay: eso necesita su propia medición.
- Ningún nivel, titular, orden ni cifra. Sin interruptor ni migración.

## Lo que falta medir

Se escribió el 28-dic-2026 con el servidor fuera de alcance por el viaje del dueño. **Antes de fusionar,** en producción y en solo lectura: de los artículos que enseñan hoy las noticias generales, cuántos llevan idioma y cuáles no. Los medios que no están en el directorio (los nombrados a mano y los de las listas nuevas) van sin idioma; si son muchos de los que se enseñan, el paso siguiente es añadir el idioma a esas listas.

## Cómo se comprobó

- Pruebas nuevas: `backend/tests/unit/test_page_lang_ia633.py` (la dirección, el directorio, el orden de las tres, la respuesta con el campo y sin él, y que ningún escritor de artículos guarda un idioma).
- Los ejemplos del contrato: `portada_barrido` trae un artículo con el idioma guardado, otro con el de su dirección y otro sin ninguno. Los de 1.2.0 quedan en `C-06/anteriores/1.2.0/`.
- La web: el tipo `StorySource` lleva `lang?`. Lo que hace con él es de UX.

## Cómo volver atrás

Revertir el PR. No hay dato guardado que deshacer.
