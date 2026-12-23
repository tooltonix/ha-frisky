"""What may be seen of a partner's mood: by everybody (PRIV-1) and by its owner (SRV-4)."""

from __future__ import annotations

from typing import Any

from .engine import CoupleState, can_withdraw
from .models import Outcome, PartnerSettings, Response
from .rules import RuleSet

HIDDEN = "hidden"
NOT_SET = "not_set"


def shows_mood(owner: PartnerSettings, other: PartnerSettings, *, reciprocal: bool) -> bool:
    """Whether ``owner``'s mood is visible to everybody (07 §1)."""
    return owner.share and (other.share or not reciprocal)


def visible_mood(
    mood_id: str | None,
    owner: PartnerSettings,
    other: PartnerSettings,
    rules: RuleSet,
    *,
    reciprocal: bool,
) -> str:
    """Return the label to expose for ``owner``'s mood, or ``hidden`` / ``not_set``.

    This is the only function that may turn a real mood into a value everybody can see. Without
    sharing it is always ``hidden``, whether a mood is set or not (PRIV-5).
    """
    if not shows_mood(owner, other, reciprocal=reciprocal):
        return HIDDEN
    mood = rules.get(mood_id) if mood_id else None
    return mood.label if mood else NOT_SET


def own_view(state: CoupleState, partner_id: str) -> dict[str, Any]:
    """Return what ``partner_id`` may know: the own mood and the outcome (SRV-4).

    Must not depend on anything the other partner did before it leads to an outcome, otherwise the
    owner would learn that something changed (PRIV-10, PRIV-11).
    """
    mood = state.moods.get(partner_id)
    match = state.outcome is Outcome.MATCH and not state.chose_again(partner_id)  # MATCH-18
    response = state.episode[partner_id].response if match else Response.NONE
    open_match = match and state.response_result is Response.NONE
    confirmed = match and state.response_result is Response.ACCEPTED
    accepted = [p for p, e in state.episode.items() if match and e.response is Response.ACCEPTED]
    since = state.outcome_since if match else None  # MATCH-20
    until = state.match_until if match else None
    pending = state.pending.get(partner_id)
    return {
        "mood": {
            "mood_id": mood.mood_id,
            "set_at": mood.set_at.isoformat(),
            "expires_at": mood.expires_at.isoformat(),
            "extended": mood.extended,
        }
        if mood
        else None,
        "pending": {"since": pending.since.isoformat(), "until": pending.until.isoformat()}
        if pending
        else None,  # LIFE-22: only the own one, never that the other partner is choosing
        "outcome": (Outcome.MATCH if match else Outcome.NONE).value,
        "outcome_since": since.isoformat() if since else None,
        "match_until": until.isoformat() if until else None,
        "can_withdraw": can_withdraw(state, partner_id),
        "can_respond": open_match and response is Response.NONE,
        "response": response.value,
        "partner_accepted": any(p != partner_id for p in accepted)
        and (confirmed or response is Response.NONE),  # MATCH-16
        "match_accepted": confirmed,
    }
