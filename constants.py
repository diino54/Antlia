"""Settings shared by the whole program."""
import os
import sys

APP_TITLE = "Antlia"
# Name from before the project was called Antlia, kept so existing settings still work.
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".steam_toolkit.json")
FAMILY_PATH = os.path.join(os.path.expanduser("~"), ".steam_toolkit_family.json")
POLL_EVERY = 10                   # seconds between API checks for the new playtime
POLL_MAX = 180                    # how long we wait for the API to update (seconds)
SETTLE = 60                       # extra wait when the new playtime is still below the target
LAUNCH_WAIT = 600                 # how long we wait for the user to start a game (seconds)
LOAD_WAIT = 20                    # time a started game gets before its cloud files go (seconds)
SYNC_WAIT = 90                    # how long Steam may take to sync after a game closes (seconds)
LOGIN_WAIT = 600                  # how long we wait for a QR code to be scanned (seconds)

IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"
LIB_NAME = "steamclient64.dll" if IS_WIN else ("steamclient.dylib" if IS_MAC else "steamclient.so")
