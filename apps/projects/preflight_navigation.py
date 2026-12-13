"""Keep a bounded, per-session return to an unapproved preflight selection."""

from uuid import uuid4

from django.core.signing import BadSignature, Signer
from django.urls import reverse

SESSION_KEY = "project_preflight_navigation"
MAX_SELECTIONS = 6
ROUTES = {"FULL": "project_preflight", "EXCERPT": "project_excerpt"}


def _signer(request, project_id):
    return Signer(salt=f"{SESSION_KEY}:{request.session.session_key}:{project_id}")


def remember(request, project_id, kind, variant, report):
    navigation = {
        "project": str(project_id),
        "kind": kind,
        "variant": variant,
        "participants": [str(value) for value in report.session.participants],
        "positions": [str(value) for value in report.session.positions],
    }
    recent = request.session.get(SESSION_KEY, {})
    for key, saved in recent.items():
        if saved == navigation:
            return key
    key = _signer(request, project_id).sign(f"{kind}:{uuid4().hex}")
    request.session[SESSION_KEY] = dict([*recent.items(), (key, navigation)][-MAX_SELECTIONS:])
    return key


def recalled(request, project_id, key):
    saved = request.session.get(SESSION_KEY, {}).get(key)
    if saved and saved["project"] == str(project_id):
        return saved
    return None


def return_url(request, project_id, key):
    saved = recalled(request, project_id, key)
    if saved:
        kind = saved["kind"]
    elif key:
        try:
            kind, _, _nonce = _signer(request, project_id).unsign(key).partition(":")
        except BadSignature:
            return None
    else:
        return None
    return reverse(ROUTES[kind], args=[project_id], query={"resume": key})
