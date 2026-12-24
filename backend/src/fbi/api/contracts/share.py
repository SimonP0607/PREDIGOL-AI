"""A shared match, for the preview of its link (PM-14-09)."""

from __future__ import annotations

from pydantic import Field

from fbi.api.contracts.common import Contract


class SharedMatch(Contract):
    """What a chat shows under the link of a match. In Spanish: whoever draws a preview has no language of its own."""

    title: str = Field(description="«Newcastle vs Manchester City», or with the final score «Once Caldas 1-0 Junior».")
    description: str = Field(description="The competition, the day and the round, and the hour in Colombia or how it ended.")
    image: str = Field(description="The path of the picture (JPEG, 1200 x 630), with a mark that changes when what it says does.")
