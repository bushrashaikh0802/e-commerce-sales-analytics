from .models import Dataset
from .roles import has_role, role_of


def app_context(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    datasets = list(Dataset.objects.filter(status=Dataset.Status.READY).only("id", "name"))
    active_id = request.session.get("dataset_id")
    active = next((d for d in datasets if d.id == active_id), datasets[0] if datasets else None)
    return {
        "role": role_of(user),
        "can_edit": has_role(user, "Analyst"),
        "is_admin": has_role(user, "Admin"),
        "nav_datasets": datasets,
        "active_dataset": active,
    }
