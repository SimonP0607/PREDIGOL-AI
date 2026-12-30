"""C-06, the news (AD-G07, IA-121; the front page's order AD-G06, IA-120): the stories of ``news.stories`` with their articles
(``news.items``) and who they name (``news.item_entities``), in four views - one body each, as ``view`` says:

* ``portada`` - the front page (maqueta 08): the lead, «Última hora», «Tus equipos», the featured stories (``front-v1``) and the count
  of each category;
* ``noticia`` - one story (maqueta 09): PrediGol's own headline and essentials, the level and why, every source with its time and link,
  who it names (role, method, confidence), how it bears on a match, «Cómo se fue sabiendo» and the related stories; a story withdrawn
  at a request is ``retirado_por_derechos`` and nothing of it travels (one in the moderation queue, ``pendiente_derechos``);
* ``busqueda`` - search and filters (maqueta 10): PostgreSQL's full text over PrediGol's own words and the names of what the stories
  name, by country, competition, team, player, dates, category and level, with the facets counted before the filters;
* ``partido`` - the stories of a match (maqueta 15): of the match or its two teams, inside its window.

Routes (additive: ``GET /news``, ``/today/news`` and ``/matches/{id}/news`` of BE-040 keep their shape and what they read):

* public, 404 unless ``FBI_NEWS_FEED`` and ``FBI_NEWS_V2`` are both on - ``GET /api/v1/news/v2`` (portada; ``busqueda`` with ``q`` or
  a filter), ``GET /api/v1/news/{item_id}`` (``item_id`` is the story's key), ``GET /api/v1/matches/{fixture_id}/news/v2``;
* private (``require_admin``, no switch) - the same under ``/api/v1/admin/intelligence/news…``.

What NEVER travels in the public projection: an article's text, title or picture (none is stored; the image is a monogram), its author
(``pendiente_derechos`` until the lawyer answers), a source that may publish nothing, PrediGol's own text of a story none of whose
sources allows a summary (``pendiente_derechos``), a story in moderation or withdrawn, and any link to a selection. Of an absence, only its
state: nothing medical. The private projection adds the moderation state, the withheld sources, the own text whatever the rights, the
author as seen and the links of the evaluations that used the story (AD-G08).

1.1.0 (C-06 1.1, plan de correcciones UX/UI, AP-N01 to AP-N06, AP-P11) - additive, every new field optional and absent from an answer
of 1.0.0: four more categories (``premios``, ``ceremonias``, ``polemicas``, ``actualidad``; with ``fichajes`` and ``selecciones`` the
general news the plan asks for); PrediGol's own text in English next to the Spanish (``headline_en``, ``summary_en``, ``essentials_en``:
the writer ``news-text-v1`` already writes both, under the same rights); and per match whether and when the web was searched for it
(``searched_at``) and how many pages were read (``sources_checked``; IA-016's record). A story with no match, linked to a club, a national
team or a player, is already a story of the front page and of the search by ``team`` / ``player``: nothing new is needed for it.

1.2.0 (C-06 1.2, IA-585: the general news of the fifth axis) - additive, absent from the stories that do not have them: what kind of news a story is
(``news_type``), how much it can weigh on a team's next matches (``weight``, the scale of the news of a match), when the first of its articles was
published (``first_at``), whether it is news of a front page (``highlight``), and the crest or the photo of whom it names (``entities[].image_url``).
What a list carries changes in one thing: a story without a headline of PrediGol's own is in none of them (it is still found by its key). A story of
the sweep shows its headline while one of its articles may be shown at all - PrediGol's own sentence, the outlet's name and the link, as the news of a
match.

1.3.0 (C-06 1.3, IA-633, asked by UX on 28-dic-2026) - additive: the language of each article of a story (``sources[].lang``), so that a page can send a
reader first to one they can read. Left out when nothing says it (``fbi.ai.page_lang``).
"""

from __future__ import annotations

from typing import ClassVar, Final, Literal

from pydantic import Field, model_validator

from fbi.api.contracts.intelligence.base import (
    CODE_PATTERN,
    IntelligenceContract,
    IntelligenceModel,
    ItemList,
    Missing,
    UtcDatetime,
    _absent,
    private,
)
from fbi.api.contracts.intelligence.vocab import (
    ConfirmationLevel,
    EvaluationStep,
    FactRelation,
    StoryWarning,
)

STORY_KEY: Final = r"^st-[a-z0-9][a-z0-9-]{3,62}$"
NewsView = Literal["portada", "noticia", "busqueda", "partido"]
Category = Literal["fichajes", "bajas_y_sanciones", "declaraciones", "resultados_y_proximos", "selecciones", "colombia",
                   "internacional", "competiciones", "premios", "ceremonias", "polemicas", "actualidad"]
"""The front page's categories (AD-G03, ``fbi.news.vocab.CATEGORIES``; a test holds the two equal). 1.1.0 adds the last four."""
EntityType = Literal["team", "player", "coach", "referee", "competition", "fixture", "venue"]
Role = Literal["protagonista", "mencionado"]
LinkMethod = Literal["plantilla", "alias", "proveedor", "manual"]
StoryStatus = Literal["activa", "en_moderacion", "retirada"]
NewsTypeWord = Literal["transfer", "absence", "coach", "discipline", "statement", "stakes", "institutional", "schedule", "opinion", "other"]
"""1.2.0: the kinds of general news (``fbi.news.general.TYPES``; a test holds the two equal)."""
WeightWord = Literal["alta", "media", "baja", "sin_efecto"]
"""1.2.0: how much a story can weigh (``fbi.ai.news_reader.LEVELS``; a test holds the two equal)."""
PublishLevel = Literal["summary", "link", "none"]
FilterName = Literal["country", "competition", "team", "player", "from", "to", "category", "level", "mine"]
SortOrder = Literal["reciente", "relevante"]

RIGHTS_NOTICE_ES: Final = "Resumen elaborado por PrediGol; el artículo completo está en la fuente."
LEVEL_EXPLANATION_ES: Final[dict[str, str]] = {
    "oficial": "Lo comunicó una fuente oficial (club, liga o federación).",
    "dos_origenes": "Lo cuentan dos fuentes independientes entre sí.",
    "declaracion": "Es una declaración atribuida a su autor.",
    "un_medio": "Lo cuenta un solo medio; nadie más lo confirma todavía.",
    "rumor": "Es un rumor: ninguna fuente lo confirma.",
}
NO_LEVEL_ES: Final = "Sin nivel todavía: la historia no se ha clasificado."


class Image(IntelligenceModel):
    """Never a third party's picture: a monogram or a graphic of PrediGol's own."""

    kind: Literal["monograma", "grafico_propio"] = "monograma"


class StorySource(IntelligenceModel):
    """An article of the story: its outlet, its dates and its link. Its author waits for the lawyer (``pendiente_derechos``)."""

    name: str = Field(min_length=1)
    author: Missing
    published_at: UtcDatetime | Missing
    published_day_only: bool
    known_at: UtcDatetime = Field(description="When PrediGol first saw it.")
    url: str
    lang: str | None = Field(default=None, exclude_if=_absent, pattern=r"^[a-z]{2,3}$", description=(
        "1.3.0 (IA-633): the language the article is written in (ISO 639: «es», «en», «pt»), as what was stored with it, its address or its outlet's "
        "one language in the directory say; left out when none of them does. For sending a reader first to an article they can read."))


class StorySourcePrivate(StorySource):
    publish_level: PublishLevel = private(description="What of it may be shown now: the stricter of the copy and the policy in force.")
    source_state: str = private(pattern=CODE_PATTERN, description="Its state in the directory when it was seen.")
    author_seen: str | Missing = private(description="The author the article gave (private metadata until the lawyer answers).")
    item_id: int = private(ge=1, description="The row of news.items.")


class EntityLink(IntelligenceModel):
    type: EntityType
    id: int = Field(ge=1)
    name: str | Missing
    role: Role
    method: LinkMethod
    confidence: float = Field(ge=0, le=1)
    image_url: str | None = Field(default=None, exclude_if=_absent, description=(
        "1.2.0: the crest of the team or the photo of the player the provider gives, as the rest of the site shows them; left out when there is none."))


class OwnText(IntelligenceModel):
    headline_es: str | Missing
    summary_es: str | Missing
    text_version: str | Missing
    headline_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: the English headline.")
    summary_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: the English summary.")


class StoryCard(IntelligenceModel):
    """A story as a list shows it."""

    id: str = Field(pattern=STORY_KEY, description="The story's key: what GET /news/{item_id} takes.")
    headline_es: str | Missing = Field(description="PrediGol's own headline (AD-G04), only while a source allows a summary.")
    summary_es: str | Missing
    category: Category | Missing
    level: ConfirmationLevel | Missing
    warnings: list[StoryWarning]
    sources_count: int = Field(ge=1)
    latest_at: UtcDatetime
    sources: list[StorySource] = Field(description="Newest first.")
    entities: list[EntityLink] = Field(description="One per entity: protagonista first, then the most confident.")
    image: Image
    headline_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: PrediGol's own headline in English, under the same rights as headline_es.")
    summary_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: PrediGol's own summary in English, under the same rights as summary_es.")
    news_type: NewsTypeWord | None = Field(default=None, exclude_if=_absent, description="1.2.0: what kind of news it is; left out when it is not known.")
    weight: WeightWord | None = Field(default=None, exclude_if=_absent, description=(
        "1.2.0: how much it can weigh on a team's next matches: alta, media, baja or sin_efecto. It orders and labels; it moves no figure."))
    first_at: UtcDatetime | None = Field(default=None, exclude_if=_absent, description="1.2.0: when the first of its articles was published.")
    highlight: bool | None = Field(default=None, exclude_if=_absent, description=(
        "1.2.0: true for news of a front page - a great name or a giant club in something out of the ordinary -; false for the rest of the general news; "
        "left out of the other stories."))


class StoryCardPrivate(StoryCard):
    sources: list[StorySourcePrivate]  # type: ignore[assignment]  # the private variant of each source
    sources_count: int = Field(ge=0, description="The articles a reader may see: 0 for a story of the private queue none of whose sources "
                                                 "may be shown yet (the public card always has at least one).")
    status: StoryStatus = private(description="activa, en_moderacion (the private queue) or retirada (at a request).")
    status_reason: str | Missing = private(description="Why it is in moderation or withdrawn.")
    story_version: int = private(ge=1, description="The version of the story shown.")
    claim_type: str | Missing = private(description="The directory's type of claim of the story.")
    lang: str | Missing = private(description="Its language (AD-G03).")
    country: str | Missing = private(description="Its country (AD-G03).")
    own_text: OwnText = private(description="PrediGol's own text whatever the rights of its sources (the owner moderates it).")
    withheld_sources: list[StorySourcePrivate] = private(description="Articles whose source may publish nothing now.")

    def shown_in_public(self) -> bool:
        return self.status == "activa"


class CategoryCount(IntelligenceModel):
    category: Category
    n: int = Field(ge=0)


class Front(IntelligenceModel):
    """The front page (``front-v2``): each block empty with its reason, never filled with something else."""

    lead_story: StoryCard | Missing
    breaking: ItemList[StoryCard] = Field(description="«Última hora»: only stories with a structured publication date.")
    mine: ItemList[StoryCard] = Field(description="«Tus equipos»: sin_favoritos when the reader follows nothing.")
    featured: ItemList[StoryCard]
    counts: list[CategoryCount] = Field(description="Stories per category in the window, before any filter.")
    window_hours: int = Field(ge=1)
    order_version: str = Field(pattern=r"^front-v\d+$")


class FrontPrivate(Front):
    lead_story: StoryCardPrivate | Missing
    breaking: ItemList[StoryCardPrivate]  # type: ignore[assignment]
    mine: ItemList[StoryCardPrivate]  # type: ignore[assignment]
    featured: ItemList[StoryCardPrivate]  # type: ignore[assignment]
    queue: ItemList[StoryCardPrivate] = private(description="The stories of the window in moderation or withdrawn.")


class MatchImpact(IntelligenceModel):
    """«Cómo afecta al partido»: a published analysis of an upcoming match used a fact of this story (C-07)."""

    fixture_id: int = Field(ge=1)
    kickoff_at: UtcDatetime
    aspect_es: str = Field(min_length=1)
    analysis_published: bool


class TimelineEntry(IntelligenceModel):
    """«Cómo se fue sabiendo»: each article as PrediGol saw it, with the story's level at that moment."""

    known_at: UtcDatetime
    level: ConfirmationLevel | Missing
    source: str = Field(min_length=1)


class RelatedStory(IntelligenceModel):
    id: str = Field(pattern=STORY_KEY)
    headline_es: str | Missing
    level: ConfirmationLevel | Missing
    headline_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: the English headline.")


class AnalysisLink(IntelligenceModel):
    """An evaluation of a match that looked at a fact read from an article of this story (``intel.eval_sources``)."""

    fixture_id: int = Field(ge=1)
    evaluation: EvaluationStep
    evaluation_version: int = Field(ge=1)
    known_at: UtcDatetime
    relation: FactRelation


class StoryDetail(StoryCard):
    essentials_es: str | Missing = Field(description="Two or three sentences of PrediGol's own (AD-G04).")
    level_explanation_es: str
    match_impact: MatchImpact | Missing
    timeline: list[TimelineEntry]
    related: ItemList[RelatedStory]
    rights_notice_es: str = RIGHTS_NOTICE_ES
    essentials_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: the essentials in English.")


class StoryDetailPrivate(StoryDetail, StoryCardPrivate):
    analyses: ItemList[AnalysisLink] = private(description="Every evaluation that used it, published or not (AD-G08).")


class FilterApplied(IntelligenceModel):
    name: FilterName
    value: str = Field(min_length=1)


class FacetCount(IntelligenceModel):
    code: str = Field(pattern=CODE_PATTERN)
    n: int = Field(ge=0)


class Facets(IntelligenceModel):
    category: list[FacetCount]
    level: list[FacetCount]


class SearchHit(IntelligenceModel):
    story_id: str = Field(pattern=STORY_KEY)
    headline_es: str | Missing
    level: ConfirmationLevel | Missing
    category: Category | Missing
    sources_count: int = Field(ge=1)
    latest_at: UtcDatetime
    headline_en: str | Missing | None = Field(default=None, exclude_if=_absent, description="1.1.0: the English headline.")
    news_type: NewsTypeWord | None = Field(default=None, exclude_if=_absent, description="1.2.0: as in the card.")
    weight: WeightWord | None = Field(default=None, exclude_if=_absent, description="1.2.0: as in the card.")
    highlight: bool | None = Field(default=None, exclude_if=_absent, description="1.2.0: as in the card.")


class Search(IntelligenceModel):
    query: str
    normalized: str
    sort: SortOrder
    filters_applied: list[FilterApplied]
    facets: Facets = Field(description="Counted over the stories the text matched, before the other filters.")
    results: ItemList[SearchHit]
    total: int = Field(ge=0)
    next_offset: int | None = Field(default=None, ge=1, exclude_if=lambda v: v is None,
                                    description="The offset of the next page; left out on the last one.")


class MatchStories(IntelligenceModel):
    fixture_id: int = Field(ge=1)
    kickoff_at: UtcDatetime
    window_from: UtcDatetime = Field(description="The previous match of either team (or 14 days before): older news is not this match's.")
    stories: ItemList[StoryCard]
    searched_at: UtcDatetime | Missing | None = Field(
        default=None, exclude_if=_absent,
        description="1.1.0 (AP-P11): the newest search of the web for this match (IA-016); sin_datos when it was never searched; "
                    "left out when the record could not be read this time.")
    sources_checked: int | Missing | None = Field(
        default=None, ge=0, exclude_if=_absent,
        description="1.1.0 (AP-P11): pages read for this match across the passes (0 when never searched); sin_datos when a pass "
                    "did not count them; left out when the record could not be read.")


class MatchStoriesPrivate(MatchStories):
    stories: ItemList[StoryCardPrivate]  # type: ignore[assignment]
    analyses: ItemList[AnalysisLink] = private(description="The evaluations of this match that used a fact of these stories.")


class News(IntelligenceContract):
    """C-06, public projection: one of ``front``, ``story``, ``search`` or ``match``, as ``view`` says."""

    CONTRACT_ID: ClassVar[str] = "C-06"
    CONTRACT_VERSION: ClassVar[str] = "1.3.0"

    view: NewsView
    front: Front | None = Field(default=None, exclude_if=_absent)
    story: StoryDetail | Missing | None = Field(default=None, exclude_if=_absent,
                                                description="retirado_por_derechos (withdrawn) or pendiente_derechos (in moderation).")
    search: Search | None = Field(default=None, exclude_if=_absent)
    match: MatchStories | None = Field(default=None, exclude_if=_absent)

    @model_validator(mode="after")
    def _one_body(self) -> News:
        want = {"portada": "front", "noticia": "story", "busqueda": "search", "partido": "match"}[self.view]
        given = [k for k in ("front", "story", "search", "match") if getattr(self, k) is not None]
        if given != [want]:
            raise ValueError(f"a {self.view} answer carries {want} and nothing else")
        return self


class NewsPrivate(News):
    """C-06, private projection (``require_admin``)."""

    front: FrontPrivate | None = Field(default=None, exclude_if=_absent)
    story: StoryDetailPrivate | Missing | None = Field(default=None, exclude_if=_absent)
    match: MatchStoriesPrivate | None = Field(default=None, exclude_if=_absent)
    story_status: StoryStatus | Missing = private(
        description="The status of the story asked for (noticia), even when not shown: a story in moderation or withdrawn is not served "
                    "here in either projection - the owner opens it in the moderation console (GET /admin/news/stories/{story_key}).")
