"""The proposals of change the owner has not decided, for the Intelligence console (plan RP-8.4; C-11 1.6.0). READ ONLY.

The register of proposals and signatures (``fbi.proposals``, revision 0165) belongs to the owner's command (``scripts/ia_proposals.py``): no route,
job or agent may import it (``tests/unit/test_proposals.py``), because a proposal changes nothing and only the owner's signature, given outside
the product, lets one be applied. The console still has to SHOW what waits for that signature - until now the owner only saw it by running the
command. So this module reads the three tables with statements of its own and imports nothing of the register:

* the proposals without a decision, the newest first (never their evidence: the owner reads it, with the digest he signs, in his command);
* every proposal by what happened to it - the same five states the register derives (``fbi.proposals.Row.status``);
* the plan's indicator of RP-8.4: experiments whose current verdict is a success and that carry no proposal yet (the descriptive ones aside).

What it repeats from the register (the version, the states, the descriptive experiments) is pinned against it by ``tests/unit/test_pending_proposals.py``.
It holds no statement that writes, and the route that calls it runs in the console's read-only transaction.
"""

from __future__ import annotations

from typing import Final

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.console import (
    PROPOSAL_STATUSES,
    PROPOSALS_SHOWN,
    PendingProposal,
    ProposalCount,
    Proposals,
)
from fbi.api.repositories import Conn, fetch_all, fetch_one

VERSION: Final = "proposals-v1"
DESCRIPTIVE: Final[tuple[str, ...]] = ("EXP-E7", "EXP-E8")
"""The experiments whose protocol is descriptive: their table is measured, not won, so a success proposes nothing (``fbi.proposals.DESCRIPTIVE``)."""
NO_DATA: Final = Missing(missing_reason="sin_datos")
RELATIONS: Final[tuple[str, ...]] = ("ai.change_proposals", "ai.change_signatures", "ai.change_applications", "analytics.experiment_verdicts")
"""What the block reads (revisions 0165 and 0183): the console's schema check names the ones a database behind the code lacks."""

PENDING_SQL: Final = """
SELECT p.id, p.kind, p.target, p.current_version, p.proposed_version, p.proposed_by, p.reason, p.evidence_hash, p.created_at
  FROM ai.change_proposals p
 WHERE NOT EXISTS (SELECT 1 FROM ai.change_signatures s WHERE s.proposal_id = p.id)
 ORDER BY p.id DESC LIMIT %(limit)s
"""
OLDEST_SQL: Final = """
SELECT min(p.created_at) AS oldest
  FROM ai.change_proposals p
 WHERE NOT EXISTS (SELECT 1 FROM ai.change_signatures s WHERE s.proposal_id = p.id)
"""
COUNTS_SQL: Final = """
SELECT x.status, count(*) AS n
  FROM (SELECT CASE WHEN EXISTS (SELECT 1 FROM ai.change_applications a WHERE a.proposal_id = p.id AND a.kind = 'revertida') THEN 'revertida'
                    WHEN EXISTS (SELECT 1 FROM ai.change_applications a WHERE a.proposal_id = p.id AND a.kind = 'aplicada') THEN 'aplicada'
                    WHEN s.decision = 'firmada' THEN 'firmada'
                    WHEN s.decision = 'rechazada' THEN 'rechazada'
                    ELSE 'pendiente_de_firma' END AS status
          FROM ai.change_proposals p LEFT JOIN ai.change_signatures s ON s.proposal_id = p.id) x
 GROUP BY x.status
"""
WITHOUT_SQL: Final = """
SELECT count(*) AS n
  FROM analytics.experiment_verdicts_latest v
 WHERE v.verdict = 'exito' AND NOT (v.experiment = ANY(%(descriptive)s))
   AND NOT EXISTS (SELECT 1 FROM ai.change_proposals p, jsonb_array_elements(p.evidence_refs) r
                    WHERE r->>'table' = 'analytics.experiment_verdicts' AND r->>'id' = v.id::text)
"""
"""A verdict carries a proposal when one names it among its references, wherever that proposal stands (as ``scripts.ia_proposals verdicts`` counts)."""


def read(conn: Conn) -> Proposals:
    """The block of the console. Raises what the database raises (the console turns it into the class of the error)."""
    counts = {str(r["status"]): int(r["n"]) for r in fetch_all(conn, COUNTS_SQL)}
    unknown = sorted(set(counts) - set(PROPOSAL_STATUSES))
    if unknown:
        raise ValueError(f"unknown proposal status {unknown!r}")
    pending = [PendingProposal(id=int(r["id"]), kind=r["kind"], target=str(r["target"]), current_version=str(r["current_version"]),
                               proposed_version=str(r["proposed_version"]), proposed_by=r["proposed_by"], reason=str(r["reason"]).strip(),
                               evidence_hash=str(r["evidence_hash"]), created_at=r["created_at"])
               for r in fetch_all(conn, PENDING_SQL, {"limit": PROPOSALS_SHOWN})]
    oldest = fetch_one(conn, OLDEST_SQL)
    without = fetch_one(conn, WITHOUT_SQL, {"descriptive": list(DESCRIPTIVE)})
    return Proposals(
        version=VERSION, can_sign_here=False, pending_total=counts.get("pendiente_de_firma", 0), pending=pending,
        oldest_pending_at=NO_DATA if oldest is None or oldest["oldest"] is None else oldest["oldest"],
        counts=[ProposalCount(status=s, n=counts.get(s, 0)) for s in PROPOSAL_STATUSES],
        successes_without_proposal=0 if without is None else int(without["n"]))


__all__ = ["COUNTS_SQL", "DESCRIPTIVE", "OLDEST_SQL", "PENDING_SQL", "RELATIONS", "VERSION", "WITHOUT_SQL", "read"]
