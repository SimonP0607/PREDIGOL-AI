"""IA-256: the rules review (rules-review-v2) warns of a kick-off change only when it was observed after the selection was made."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fbi.ai.review import RULES_VERSION, Candidate, changes_after_selection

KO = datetime(2026, 12, 3, 18, 0, tzinfo=UTC)


def _cand(**kw: object) -> Candidate:
    return Candidate(fixture_id=1, market_key="1X2", selection="home", line=Decimal(0), p_model=Decimal("0.55"), kickoff_at=KO, **kw)  # type: ignore[arg-type]


def _change(at: datetime) -> dict[str, str]:
    return {"observed_at": at.isoformat(), "before": KO.isoformat(), "after": (KO - timedelta(minutes=30)).isoformat()}


def test_the_version_was_raised_because_the_decision_logic_changed() -> None:
    assert RULES_VERSION == "rules-review-v2"


def test_a_change_seen_before_the_price_was_quoted_is_not_a_warning() -> None:
    price_at = KO - timedelta(hours=5)
    assert changes_after_selection([_change(KO - timedelta(days=3))], _cand(price_at=price_at)) == []


def test_a_change_seen_after_the_price_was_quoted_is_a_warning() -> None:
    price_at = KO - timedelta(hours=5)
    later = _change(KO - timedelta(hours=4))
    assert changes_after_selection([_change(KO - timedelta(days=3)), later], _cand(price_at=price_at)) == [later]


def test_the_moment_of_the_selection_wins_over_the_price_when_it_is_known() -> None:
    selected_at = KO - timedelta(days=2)
    seen = _change(KO - timedelta(days=1))
    assert changes_after_selection([seen], _cand(selected_at=selected_at, price_at=KO - timedelta(hours=1))) == [seen]
    assert changes_after_selection([_change(KO - timedelta(days=3))], _cand(selected_at=selected_at)) == []


def test_with_no_moment_to_compare_with_nothing_is_claimed() -> None:
    assert changes_after_selection([_change(KO - timedelta(days=1))], _cand()) == []
