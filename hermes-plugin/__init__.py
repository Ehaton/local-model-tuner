"""Local Model Tuner for Hermes. The page is in desktop/plugin.js and its backend in dashboard/plugin_api.py."""


def register(ctx) -> None:
    return None   # no tools or hooks: only the user can change settings, not an agent
