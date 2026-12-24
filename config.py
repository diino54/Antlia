"""Reading and writing the settings file."""
import json
import os

from constants import CONFIG_PATH


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(cfg, dict):
        return {}
    # Older versions stored a library taken from a game here; it is no longer used.
    cfg.pop("dll", None)
    if "steam_api" in os.path.basename(str(cfg.get("lib") or "").rstrip("/\\")):
        del cfg["lib"]
    return cfg


def write_private(path, data):
    """Replaces a JSON file in one step, readable only by the user. Raises OSError."""
    path = os.path.realpath(path)
    fresh = path + ".new"
    with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
              encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(fresh, path)


def save_config(cfg):
    write_private(CONFIG_PATH, cfg)
