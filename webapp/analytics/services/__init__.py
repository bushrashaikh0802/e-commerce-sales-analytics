"""Business logic, kept out of views so it can be reused by the API, reports,
management commands and tests."""

import sys

from django.conf import settings

# Reuse the project's existing analytics module (python/analysis.py).
_py = str(settings.CIQ_PYTHON_DIR)
if _py not in sys.path:
    sys.path.insert(0, _py)
