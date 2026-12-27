"""The families with their level re-adjusted every week, kept beside them (sixth axis, IA-564): ``family-level-v1``. SHADOW.

WHAT IT IS. A family (``fbi.families``: the goals of each half, the corners, the cards) states the mean of each side's count from the
strengths of the two teams. Read over twelve months of matches it had not seen (IA-560), its means sit a little off what happens - the
cards and the yellow cards some 5 % high, the corners 1 % low, the goals of a half 2 to 3 % low - and so does every line it states. The
research variant ``recent-level:28`` (``fbi.families.variants``) multiplies the mean of each side by what was observed over what the
family predicted in the 28 days before the week, and on those same twelve months it brings every ladder closer to what happened (the
largest gap of the cards' total lines from 3.9 points to 0.7, the yellow cards' from 4.0 to 0.8, the corners' from 1.4 to 0.5) with a
log loss that is a little better on every one. The owner's decision (26-dec-2026): keep that version beside each family, in shadow,
with a weekly scoreboard, and decide with two weeks of it whether it becomes the one that is used.

* ``level``   the week (Monday 00:00 UTC), the factor of each count and how it is measured. Pure but for the families' own library.
* ``job``     the switch (``FBI_FAMILY_LEVEL``: ``off`` by default, or ``shadow``) and one pass: the family's own fit of each upcoming
              match, its means multiplied by the week's factor, stated with the family's own dispersion and written in the forecast
              table under a version of its own, only beside a market the family has stated.
* ``board``   the scoreboard: the two versions on the same matches, lines and selections, against what happened.
* ``own``     the counts NO family states - the shots and the shots on target (IA-567, ``family-own-v1``, switch ``FBI_FAMILY_OWN``):
              the same kind of count, born with the week's level because as it is it sits 3 % low, written under a version of its
              own that the owner's sheet of a match reads. It has nothing to be kept beside; see its own module.

WHY A PACKAGE OF ITS OWN. Not ``fbi.families``: the version of a family's model is keyed by the fingerprint of the sources of that
package (``fbi.families.versioning``), so a file added there renews the version of the four families and the record they gather starts
again - and a shadow must not move what it is compared with. It uses the families as a library (their history, their fit, their
dispersion, their markets), and nothing under ``src/fbi`` imports it: the worker's clock runs its pass right after the families' own
(``apps/worker/scheduler.py``) and the owner's command (``scripts/ia_family_level.py``) reads it.

WHO READS IT. The rows carry the version ``family-level-v1``. Every reader of the forecast table asks for a version by name, and one asks
for these: the board of prices of a match (C-14, ``fbi.api.services.reader_lines``, IA-571; the owner, 26-dec-2026: «quiero que cada cuota
tenga su probabilidad»), one line at a time and only the lines that passed their measurement against matches already played. No packet,
pick, parlay, chronicle or decision reads them; the two readers that ask for no
version (whether a market has a forecast at all) find the same markets the family already wrote, because a levelled market is only ever
written beside the family's. The shots of ``own`` are markets nothing else states, so those two readers do see that a forecast exists:
the administrator's availability console says of a market of shots «probabilidad calculada: sí, autorizada: no», and the weekly
measurement of the catalogue counts its matches with a model - neither changes the state of the market (one house prices it, and
``evaluable`` needs three and a validated calibrator).
"""
