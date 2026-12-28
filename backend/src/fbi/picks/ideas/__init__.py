"""A pick born from the reading of its match (IA-635; the owner's seventh axis, approved whole on 28-dic-2026).

WHY
---
Until this package a pick was born of the distance between a model nobody had corrected and a price, and its reason was written afterwards. Measured on
the owner's board on 28-dic-2026: 618 picks of 135 matches, 324 of them the same market and side at two or more lines, twelve matches with picks
against each other; the figure of the pick 9.9 points over the one the page gives beside the same price; a sentence of why in 162 of them, all of one
kind. The owner: «Mi preferencia es calidad y argumentos por encima de cuotas elevadas o gran cantidad de selecciones… de la crónica van a salir
prácticamente los picks y se justifica el porqué».

WHAT, IN ORDER
--------------
1. ``sheet``      the reading of the match: the facts its chronicle is written from (``fbi.api.services.story``), and what the page knows of who plays.
2. ``reasons``    what each fact says for and against an idea, by layer (``catalogue.LAYERS``). An idea is a sentence about the match, never about a price.
3. ``prices``     every price in force with the page's own figure (contract C-14) and the houses' consensus.
4. ``choose``     whether an idea holds (two layers or more for it, more than against it, the page's figure agreeing), the one market and line that
                  say it, and whether the price is one to take. A match may end with no pick, and says why.
5. ``answers``    the owner's ten questions, answered from what was stored, and the justification of four to six sentences - every number of it
                  checked against the answers before anything is kept.
6. ``store``      append-only: what each reading said, each pick as it was given, and what each later look at it found.
7. ``job``        the pass, with the switch ``FBI_PICK_IDEAS`` (``off``, ``shadow``, ``on``).

WHAT IT NEVER DOES
------------------
Raise a probability: the figure of a pick is the page's, whatever its reasons (measured on 18,639 matches: ten matches of form on both sides explain the
figure and add nothing to it). Create a pick from a language model: rules decide, over checked facts. Show a reader anything: with ``on``, the owner's
preview alone reads it (the owner's ninth decision: a reader sees picks after his review of the sample and 200 of them settled). Touch the method of
before, which goes on underneath as the comparison (his eighth decision).
"""
