"""
approval_store.py
-----------------
Ledger-backed approval store.

Approvals are written as ``approval_granted`` ledger events — never stored
in a separate file.  ``is_approved`` replays the ledger each time it is
called, ensuring the answer is always consistent with the persisted state
(Invariant 3: all state derives from ledger events).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from tool_runtime.py.ledger import Ledger, LedgerEvent


class ApprovalStore:
    """
    Records and queries operator approvals via the run ledger.

    Approvals are keyed by ``envelope_id``.  An envelope is considered
    approved as soon as at least one ``approval_granted`` event referencing
    that ``envelope_id`` exists in the ledger.
    """

    def __init__(self, ledger: Ledger) -> None:
        self._ledger = ledger

    def approve(
        self,
        envelope_id: str,
        *,
        approved_by: str,
        notes: str = "",
    ) -> str:
        """
        Record an approval for *envelope_id*.

        :param envelope_id: The envelope being approved.
        :param approved_by: Identity of the approving operator.
        :param notes:       Optional free-text rationale.
        :returns: The new ``approval_id`` (UUID string).
        """
        approval_id = str(uuid.uuid4())
        self._ledger.append(
            LedgerEvent(
                "approval_granted",
                {
                    "approval_id": approval_id,
                    "envelope_id": envelope_id,
                    "approved_by": approved_by,
                    "approved_at": datetime.now(timezone.utc).isoformat(),
                    "notes": notes,
                },
            )
        )
        return approval_id

    def is_approved(self, envelope_id: str) -> bool:
        """
        Return ``True`` if any ``approval_granted`` event in the ledger
        references *envelope_id*.
        """
        for ev in self._ledger.replay():
            if (
                ev.event_type == "approval_granted"
                and ev.payload.get("envelope_id") == envelope_id
            ):
                return True
        return False
