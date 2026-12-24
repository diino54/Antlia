"""Finding the Steam client library and talking to it."""
import ctypes
import os
import sys
import time

from constants import CONFIG_PATH, IS_MAC, IS_WIN, LIB_NAME
from errors import ToolError


def lib_check(path):
    """Returns (ok, reason). ok is True if the library loads and is a Steam client
    library; otherwise reason says why not."""
    if not os.path.isfile(path):
        return False, "file not found"
    try:
        api = ctypes.CDLL(path)
    except OSError as e:
        reason = str(e)
        if "ELFCLASS32" in reason or "wrong ELF class" in reason:
            reason += "  (this is a 32-bit library; 64-bit Python needs a 64-bit one)"
        return False, reason
    if hasattr(api, "CreateInterface") and hasattr(api, "Steam_BGetCallback"):
        return True, ""
    return False, f"this is not the Steam client library ({LIB_NAME})"


def lib_ok(path):
    return lib_check(path)[0]


def resolve_lib(path):
    """Cleans a user-supplied path; a folder is accepted too."""
    path = os.path.expanduser(str(path or "").strip().strip('"').strip("'"))
    if len(path) > 1:
        path = path.rstrip("/\\") or path          # "steamclient.so/" -> "steamclient.so"
    if path and os.path.isdir(path):
        path = os.path.join(path, LIB_NAME)
    return path


def steam_roots():
    """Existing Steam installation folders for this platform."""
    home = os.path.expanduser("~")
    cands = []
    if IS_WIN:
        try:
            import winreg
            for hive, sub in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
                try:
                    with winreg.OpenKey(hive, sub) as key:
                        for val in ("SteamPath", "InstallPath"):
                            try:
                                cands.append(winreg.QueryValueEx(key, val)[0])
                            except OSError:
                                pass
                except OSError:
                    pass
        except ImportError:
            pass
        cands += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    elif IS_MAC:
        cands.append(os.path.join(home, "Library", "Application Support", "Steam"))
    else:
        cands += [
            os.path.join(home, ".local", "share", "Steam"),
            os.path.join(home, ".steam", "steam"),
            os.path.join(home, ".steam", "root"),
            os.path.join(home, ".steam", "debian-installation"),
            os.path.join(home, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
            os.path.join(home, "snap", "steam", "common", ".local", "share", "Steam"),
        ]
    seen, roots = set(), []
    for c in cands:
        try:
            real = os.path.realpath(c)
        except Exception:
            continue
        key = os.path.normcase(real)
        if os.path.isdir(real) and key not in seen:
            seen.add(key)
            roots.append(real)
    return roots


def find_lib():
    """The library shipped with the Steam client, or None."""
    if IS_WIN:
        subdirs = [""]
    elif IS_MAC:
        subdirs = [os.path.join("Steam.AppBundle", "Steam", "Contents", "MacOS"), ""]
    else:
        subdirs = ["linux64", "steamrt64"]
    for root in steam_roots():
        for sub in subdirs:
            p = os.path.join(root, sub, LIB_NAME)
            if lib_ok(p):
                return p
    return None


def lib_missing_hint():
    return (f"Couldn't find a working {LIB_NAME}. It ships with the Steam client, so no game "
            f"is needed. Start Steam at least once so it finishes installing. If Steam is in an "
            f"unusual place, add \"lib\": \"<path to {LIB_NAME}>\" to {CONFIG_PATH}.")


def _vcall(obj, index, restype, *argtypes):
    """Method number `index` of a C++ interface object, as a Python callable."""
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    fn = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtable[index])
    return lambda *args: fn(obj, *args)


class _Message(ctypes.Structure):
    """What Steam_BGetCallback fills in."""
    _fields_ = [("user", ctypes.c_int32), ("number", ctypes.c_int32),
                ("data", ctypes.c_void_p), ("size", ctypes.c_int32)]


class SteamSession:
    """Connection to the running Steam client on behalf of one AppID.

    The interface versions are pinned on purpose: Steam keeps old versions unchanged, so
    the method numbers below stay valid after client updates."""
    CLIENT, UTILS = b"SteamClient017", b"SteamUtils009"
    STORAGE = b"STEAMREMOTESTORAGE_INTERFACE_VERSION014"
    STATS = b"STEAMUSERSTATS_INTERFACE_VERSION012"
    # Messages about achievements: they arrived from Steam, they were saved by Steam.
    RECEIVED, STORED = 1101, 1102

    def __init__(self, lib_path, appid):
        os.environ["SteamAppId"] = os.environ["SteamGameId"] = str(appid)
        self.client, self.pipe, self.user = None, 0, 0
        try:
            self.lib = lib = ctypes.CDLL(lib_path)
            create = lib.CreateInterface
        except (OSError, AttributeError) as e:
            raise ToolError(f"Can't use the Steam client library: {e}")
        create.restype = ctypes.c_void_p
        create.argtypes = [ctypes.c_char_p, ctypes.c_void_p]
        self.client = create(self.CLIENT, None)
        if not self.client:
            raise ToolError("The Steam client library has no compatible interface.")
        i32, ptr, text = ctypes.c_int32, ctypes.c_void_p, ctypes.c_char_p
        try:
            self.pipe = _vcall(self.client, 0, i32)()                   # CreateSteamPipe
            if not self.pipe:
                raise ToolError("Can't connect to Steam. Is it running?")
            self.user = _vcall(self.client, 2, i32, i32)(self.pipe)     # ConnectToGlobalUser
            if not self.user:
                raise ToolError("Steam refused the connection. Is it logged in, and is the "
                                "game on your account? A family-shared game is also refused "
                                "while all of its copies are in use.")
            utils = _vcall(self.client, 9, ptr, i32, text)(self.pipe, self.UTILS)
            active = _vcall(utils, 9, ctypes.c_uint32)() if utils else 0    # GetAppID
            if active != int(appid):
                raise ToolError(f"Steam didn't accept AppID {appid} (it reports {active}).")
        except ToolError:
            self.close()
            raise

    def _interface(self, version):
        return _vcall(self.client, 12, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32,
                      ctypes.c_char_p)(self.user, self.pipe, version)

    def remote_storage(self):
        return self._interface(self.STORAGE)

    def user_stats(self):
        return self._interface(self.STATS)

    def wait_for(self, number, appid, seconds):
        """The result (1 is good) in a message about this game, or None if none came."""
        take, drop = self.lib.Steam_BGetCallback, self.lib.Steam_FreeLastCallback
        take.restype, take.argtypes = ctypes.c_bool, [ctypes.c_int32, ctypes.c_void_p]
        drop.restype, drop.argtypes = None, [ctypes.c_int32]
        message, deadline = _Message(), time.monotonic() + seconds
        while time.monotonic() < deadline:
            while take(self.pipe, ctypes.byref(message)):
                result = None
                if message.number == number and message.data and message.size >= 12:
                    game = ctypes.c_uint64.from_address(message.data).value
                    if game & 0xFFFFFF == int(appid):
                        result = ctypes.c_int32.from_address(message.data + 8).value
                drop(self.pipe)
                if result is not None:
                    return result
            time.sleep(0.05)
        return None

    def close(self):
        if self.user:
            _vcall(self.client, 4, None, ctypes.c_int32, ctypes.c_int32)(self.pipe, self.user)
        if self.pipe:
            _vcall(self.client, 1, ctypes.c_bool, ctypes.c_int32)(self.pipe)
        self.user = self.pipe = 0


def open_session_or_exit(lib_path, appid):
    """For worker processes: connect or exit with a readable message."""
    try:
        return SteamSession(lib_path, appid)
    except ToolError as e:
        print(f"  {e}", flush=True)
        sys.exit(2)
