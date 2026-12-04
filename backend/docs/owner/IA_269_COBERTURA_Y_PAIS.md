# IA-269 (2.ª parte) · Cobertura de noticias, un nombre por país y salud de la ingesta

*Plan de ejecución de la segunda auditoría, requisito C-16. 4-dic-2026. Sin interruptor: es lectura y una corrección del clasificador.*

## Qué pasaba (medido en producción, solo lectura, 4-dic)

- **Fuentes:** el directorio tiene 106 fuentes con su feed activo. En 7 días, 103 quedaron en «habría leído» con el motivo `not_authorised:verificada_pendiente_derechos`. La política de fuentes (IA-063) solo lee una fuente con los derechos firmados por el dueño (D4). Se leyeron 2 (83 lecturas) y 1 quedó fuera porque su robots.txt respondió 301.
- **Banco:** 550 artículos en 7 días, todos de esos 2 dominios y por RSS.
- **País:** las historias decían «España» (788) y «Spain» (129). El directorio escribe el país en español y el proveedor, el de los equipos, en inglés.

## Qué cambia

1. **Un nombre por país** (`fbi.competitions.country_names`, `countries-v1`): el nombre en inglés del proveedor. «España», «espana» y «Spain» pasan a ser «Spain»; «Estados Unidos» pasa a ser «USA». Un nombre que la tabla no conoce se deja tal cual, sin adivinar. El clasificador pasa a `classify-v3`; las historias que se revisen desde ahora llevan el país normalizado (las filas viejas no se reescriben, y la consola las cuenta ya normalizadas).
2. **robots.txt que se mudó:** se sigue hasta cinco redirecciones (RFC 9309). Un bucle o una respuesta ilegible siguen prohibiendo.
3. **Consola «Cobertura de noticias»** (`GET /admin/intelligence/news/coverage?days=7`, `news-coverage-v1`, solo SUPER_ADMIN, solo lectura):
   - salud de la ingesta: feeds, fuentes, fuentes leídas, lecturas por resultado y motivo;
   - **bloqueos** con su cuenta: `firma_del_dueno_d4` (fuentes que esperan la firma) y `robots`;
   - lo que entró al banco por ruta (RSS, búsqueda) y por dominio;
   - historias por país (ya normalizado, con cuántas etiquetas se fusionaron), categoría y nivel;
   - artículos por competición de los partidos que nombran.

## Bloqueo real

Más fuentes leídas dependen de la **firma de derechos del dueño (D4)**, no de código. La consola dice cuántas esperan. Cuando el banco de búsquedas (IA-269, 1.ª parte, `FBI_NEWS_SEARCH_BANK`) esté en sombra, la ruta «search» lo mostrará aparte.

## Vuelta atrás

Revertir el commit. No hay migración ni interruptor.
