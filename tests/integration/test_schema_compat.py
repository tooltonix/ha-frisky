"""The schema library follows Home Assistant: probatio when present, voluptuous before."""

from __future__ import annotations

import builtins
import importlib
import sys
from typing import Any

import pytest

from custom_components.frisky import schema


def test_uses_probatio_when_home_assistant_ships_it() -> None:
    try:
        import probatio  # noqa: PLC0415
    except ImportError:
        pytest.skip("Home Assistant version without probatio")
    assert schema.vol is probatio


def test_falls_back_to_voluptuous(monkeypatch: pytest.MonkeyPatch) -> None:
    import voluptuous  # noqa: PLC0415

    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "probatio":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    monkeypatch.delitem(sys.modules, "probatio", raising=False)
    reloaded = importlib.reload(schema)
    assert reloaded.vol is voluptuous
    monkeypatch.undo()
    importlib.reload(schema)
