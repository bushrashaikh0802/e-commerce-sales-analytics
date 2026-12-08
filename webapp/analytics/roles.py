"""Role-based access control.

Three roles, implemented as Django groups:

* **Viewer**  — dashboards, explore, read and download reports
* **Analyst** — Viewer + upload datasets, create reports, AI insights, schedules
* **Admin**   — Analyst + delete datasets, manage users (superusers are always Admin)
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ROLES = ["Viewer", "Analyst", "Admin"]
RANK = {name: i for i, name in enumerate(ROLES)}


def role_of(user) -> str:
    if not getattr(user, "is_authenticated", False):
        return ""
    if user.is_superuser:
        return "Admin"
    names = set(user.groups.values_list("name", flat=True))
    for r in reversed(ROLES):
        if r in names:
            return r
    return "Viewer"


def has_role(user, minimum: str) -> bool:
    r = role_of(user)
    return bool(r) and RANK[r] >= RANK[minimum]


def role_required(minimum: str):
    """View decorator: login required, then at least ``minimum`` role (else 403)."""
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(request, *args, **kwargs):
            if not has_role(request.user, minimum):
                raise PermissionDenied(f"This action needs the {minimum} role.")
            return view(request, *args, **kwargs)
        return wrapped
    return deco


def set_role(user, role: str):
    from django.contrib.auth.models import Group
    if role not in ROLES:
        raise ValueError(role)
    user.groups.remove(*Group.objects.filter(name__in=ROLES))
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    user.is_staff = role == "Admin"
    user.save(update_fields=["is_staff"])
