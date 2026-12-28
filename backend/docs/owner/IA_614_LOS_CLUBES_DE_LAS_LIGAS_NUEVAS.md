# IA-614 · Los clubes de las 43 ligas nuevas, por el nombre con que juegan hoy

**Estado (28-dic-2026): escrito y probado. Sin migración ni interruptor.**

El proveedor llama a varios clubes por un nombre viejo, cortado o mal escrito. Los de las ligas de antes ya se habían leído uno a uno (IA-509, IA-510, IA-516, IA-609). Faltaban los 595 de las 43 ligas que entraron el 27-dic. Leídos contra la lista de cada liga, 56 no eran correctos.

| Lo que decía | Lo que dice ahora | De dónde sale |
|---|---|---|
| Home United | Lion City Sailors | Tabla de la liga de Singapur |
| Albirex Niigata S | FC Jurong | La misma |
| Pusamania Borneo · Persepam Madura Utd | Borneo FC Samarinda · Madura United | Página de la liga de Indonesia |
| Imigresen | Star City FC | Calendario oficial de la liga de Malasia: son sus mismos partidos |
| Kuala Lumpur FA · Kuching FA | Kuala Lumpur City · Kuching City | El mismo calendario |
| Ho Chi Minh · Phu Dong · Công An Nhân Dân · Bình Phước | Cong An Ho Chi Minh City · Ninh Binh FC · Cong An Hanoi · Dong Nai City | Tabla de la liga de Vietnam |
| GAP Connah S Quay FC | Connah's Quay Nomads | Tabla de la liga de Gales |
| Juventus U23 · Athletic Carpi | Juventus Next Gen · AC Carpi | Tabla de la Serie C |
| ES Tunis · ES Sahel | Espérance de Tunis · Étoile du Sahel | Prensa de Túnez |
| Granada (Liga F) | Granada W, que la página escribe «Granada Femenino» | Página de la Liga F |

Las 56, con su página y su fecha, en `config/api_football/club_names.yaml`.

**Lo que arregla además del nombre:** el partido Borneo – Madura del 28-dic era el único de nuestro calendario que ninguno de los tres sitios (Kalshi, Polymarket y Smarkets) podía encontrar.

**Lo que no se ha tocado:** «SS Monopoli», porque el proveedor tiene otro «Monopoli» con partidos propios; y los de Tailandia, Baréin y Birmania, porque su lista de este año no se pudo leer entera.

## Después del despliegue

Los nombres se escriben solos con el catálogo de cada noche (`catalogue_refresh`). Después, `python -m scripts.entity_identity sync-core --apply` guarda el nombre viejo como alias: así el buscador y las noticias encuentran al club por los dos.
