"""The crests, the flags and the photos of the site, from the site itself (SEG-039).

Until now the browser of every reader asked the provider's server for each of them, 98 on one visit to Inicio: another company saw who reads PrediGol, when and which page, and a
page was as complete as that server wanted. Now a job of the worker brings them beforehand, looks at them, writes them again and leaves them on the disk, and the front door
(deploy/vps/Caddyfile, `/media/*`) gives them out without asking anybody:

* ``address``  the five forms an address may have, and no other;
* ``picture``  what is let in - a PNG, a GIF, a JPEG or a flag in SVG -, looked at and, but for the last two, written again with nothing that is not the picture and its author;
* ``book``     what there is, what is missing and when each one is asked for again (a SQLite file beside the pictures: nothing of it is in the database);
* ``mirror``   the pass: which images the site may show, in what order, and how they are asked for.

Nothing here answers a request of a reader, and no request of a reader makes this server ask the provider for anything.
"""
