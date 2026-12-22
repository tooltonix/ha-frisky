"""Schema validation library, following what the running Home Assistant ships.

Home Assistant replaced voluptuous with the API-compatible probatio after 2026.2. Older supported
releases (back to 2025.4) only have voluptuous. Import ``vol`` from here instead of either library.
"""

from __future__ import annotations

try:
    import probatio as vol
except ImportError:  # Home Assistant before probatio
    import voluptuous as vol  # type: ignore[no-redef]

__all__ = ["vol"]
