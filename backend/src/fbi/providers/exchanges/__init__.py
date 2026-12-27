"""The exchanges where people trade a football match with each other, read straight from their own public API (IA-603; the owner, 27-dic-2026: «vamos a conectar
Kalshi, Polymarket y Smarkets directo»). Kalshi and Polymarket are prediction markets, Smarkets is a betting exchange; the three answer anybody, with no account and
no key, and each is read at the pace its own answers ask for (``http``).

``base``: what an exchange says of a match, in the words of our own book of prices (``tax-v3``), what is left after its fee and which of its prices are worth telling.
``kalshi``, ``polymarket``, ``smarkets``: how each is asked and how its answer is read; the asking and the reading are apart, and the reading is pure. Nothing here
knows our matches or the database: ``fbi.ingestion.exchanges`` does. (``fbi.venues`` is another thing: the stadiums.)"""
