from datetime import datetime, timezone

import pytest

from engine import clarification_updates, deadlines


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 11, 12, tzinfo=timezone.utc).astimezone(tz)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    """The scenarios use literal December 2026 dates, which must stay in the future."""
    monkeypatch.setattr(deadlines.today_ist, "__defaults__", (FrozenDatetime.now,))
    monkeypatch.setattr(clarification_updates, "datetime", FrozenDatetime)
