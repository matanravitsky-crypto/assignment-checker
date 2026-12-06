"""בבדיקות הדוח Claude אף פעם לא נקרא באמת: `report.merge` בלי Claude זמין נשאר באיחוד הרגיל."""
from types import SimpleNamespace

import pytest

from report import merge


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    def refuse(*a, **k):
        raise RuntimeError("Claude לא זמין בבדיקות")
    monkeypatch.setattr(merge, "_suggest", SimpleNamespace(ask_claude=refuse))
