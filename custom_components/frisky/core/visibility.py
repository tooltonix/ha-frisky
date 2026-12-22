"""What may be seen of a partner's mood: by everybody (PRIV-1) and by its owner (SRV-4)."""

from __future__ import annotations

from typing import Any

from .engine import CoupleState
from .models import Outcome, PartnerSettings, Response
from .rules import RuleSet

HIDDEN = "hidden"
NOT_SET = "not_set"


def visible_mood(
    mood_id: str | None,
    owner: PartnerSettings,
    other: PartnerSettings,
    rules: RuleSet,
    *,
    reciprocal: bool,
) -> str:
    """Return the label to expose for ``owner``'s mood, or ``hidden`` / ``not_set``.

    This is the only function that may turn a real mood into a value everybody can see.
    """
    mood = rules.get(mood_id) if mood_id else None
    if mood is None:
        return NOT_SET
    if not owner.share:
        return HIDDEN
    if reciprocal and not other.share:
        return HIDDEN
    return mood.label


def own_view(state: CoupleState, partner_id: str) -> dict[str, Any]:
    """Return what ``partner_id`` may know: the own mood and the outcome (SRV-4).

    Must not depend on anything the other partner did before it leads to an outcome, otherwise the
    owner would learn that something changed (PRIV-10, PRIV-11).
    """
    mood = state.moods.get(partner_id)
    match = state.outcome is Outcome.MATCH and not state.chose_again(partner_id)  # MATCH-18
    since = state.outcome_since if match else None
    response = state.episode[partner_id].response if match else Response.NONE
    open_match = match and state.response_result is Response.NONE
    confirmed = match and state.response_result is Response.ACCEPTED
    accepted = [p for p, e in state.episode.items() if match and e.response is Response.ACCEPTED]
    times = [at for p in accepted if (at := state.episode[p].responded_at) is not None]
    if response is Response.ACCEPTED and not confirmed:
        times = [at] if (at := state.episode[partner_id].responded_at) is not None else []
    since = max(times) if times else since
    return {
        "mood": {
            "mood_id": mood.mood_id,
            "set_at": mood.set_at.isoformat(),
            "expires_at": mood.expires_at.isoformat(),
        }
        if mood
        else None,
        "outcome": (Outcome.MATCH if match else Outcome.NONE).value,
        "outcome_since": since.isoformat() if since else None,
        "can_respond": open_match and response is Response.NONE,
        "response": response.value,
        "partner_accepted": any(p != partner_id for p in accepted)
        and (confirmed or response is Response.NONE),  # MATCH-16
        "match_accepted": confirmed,
    }
