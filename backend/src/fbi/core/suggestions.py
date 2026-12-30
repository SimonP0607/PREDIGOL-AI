"""What PrediGol suggests to a reader in Colombia until they choose their own (plan UX: section 24, «arranque en frío», and A13):
one list for Home's suggested leagues (A9), Home's news (A10) and the favourites already ticked in the welcome (A13). A neutral
module - not the API's, not the customer's - so the code that reads it never loads more than this."""

from __future__ import annotations

from typing import Final

SUGGESTED_LEAGUES: Final = (239, 13, 2, 39, 140, 135, 78, 61)
"""The Liga BetPlay (Primera A), the Libertadores, the Champions League and the five big European leagues - by the provider's
league id."""
KNOWN_LEAGUES: Final = (
    *SUGGESTED_LEAGUES,
    1, 9, 34, 4, 5, 32, 10, 15,  # the World Cup, the Copa América, the qualifiers of South America, the Euro, the Nations League, Europe's qualifiers, friendlies, clubs' cup
    11, 3, 848,  # the Sudamericana, the Europa League and the Conference League
    713, 241, 143, 45, 48, 137, 81, 66, 73,  # the cups: Colombia's two, Spain, England's two, Italy, Germany, France and Brazil
    128, 71, 262, 253, 94, 88, 203, 307, 40, 242, 265, 281, 299, 144, 179, 233,  # Argentina, Brazil, Mexico, the United States, Portugal, the Netherlands, Turkey...
    141, 136, 79, 62, 240, 712,  # the second divisions of the five big leagues, Colombia's and its women's league
)
"""The order in which a reader in Colombia is told a day's matches (UX-578), by the provider's league id: the suggested ones and then the ones they have heard of. The rest
goes after them. The first morning of the group in Telegram, 28 December 2026, none of the suggested leagues played, and the day began with the second division of Saudi
Arabia, by its hour."""
SUGGESTED_TEAM: Final = "Colombia"
"""And the national team (the senior side: ``is_national`` and this exact name)."""
