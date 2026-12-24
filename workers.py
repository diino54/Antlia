"""Worker processes: one Steam session = one process = one AppID."""
import ctypes
import json
import sys
import threading
import time

from achievements import protected
from steam_client import _vcall, open_session_or_exit


def _stop_listener(event):
    """Sets the event on "stop", and also when the pipe ends because Antlia is gone."""
    def run():
        try:
            for line in sys.stdin:
                if line.strip() == "stop":
                    break
        finally:
            event.set()
    threading.Thread(target=run, daemon=True).start()


def idle_worker(appid, minutes, lib_path):
    session = open_session_or_exit(lib_path, appid)
    stop = threading.Event()
    _stop_listener(stop)
    start, last = time.time(), -100.0
    try:
        while not stop.is_set():
            done = (time.time() - start) / 60
            if done >= minutes:
                break
            if time.time() - last >= 10:
                print(f"  idling: {done:.1f} / {minutes} min", flush=True)
                last = time.time()
            stop.wait(1)
    finally:
        session.close()
    print("  session finished", flush=True)


def cloud_worker(appid, lib_path, delete):
    print(f"  library: {lib_path}", flush=True)
    session = open_session_or_exit(lib_path, appid)
    rs = session.remote_storage()
    if not rs:
        print("  Steam gave no access to Remote Storage for this AppID.", flush=True)
        session.close()
        sys.exit(3)

    file_delete = _vcall(rs, 6, ctypes.c_bool, ctypes.c_char_p)
    file_count = _vcall(rs, 18, ctypes.c_int32)
    file_name_and_size = _vcall(rs, 19, ctypes.c_char_p, ctypes.c_int32,
                                ctypes.POINTER(ctypes.c_int32))

    count = file_count()
    files = []
    for i in range(count):
        size = ctypes.c_int32(0)
        name = file_name_and_size(i, ctypes.byref(size))
        files.append((name, size.value))
    total = sum(s for _, s in files)
    print(f"  Files in cloud: {count}  (total {total / 1024:.1f} KB)", flush=True)
    for name, size in files[:50]:
        print(f"    - {name.decode(errors='replace')}  ({size} B)", flush=True)
    if len(files) > 50:
        print(f"    ... and {len(files) - 50} more", flush=True)
    if count == 0:
        print("  (0 files: the game may use Auto-Cloud, which this API can't see)", flush=True)

    if delete and files:
        deleted = sum(1 for name, _ in files if file_delete(name))
        print(f"  Deleted: {deleted}/{len(files)}", flush=True)
        print("  Waiting for the cloud to sync...", flush=True)
        time.sleep(10)
    session.close()


def achievement_worker(appid, lib_path):
    """Reads {name: whether it should be unlocked} from the first line of the input."""
    try:
        wanted = json.loads(sys.stdin.readline())
    except ValueError:                 # Antlia is gone, or Stop came first
        sys.exit("  Stopped before anything was changed.")
    session = open_session_or_exit(lib_path, appid)
    try:
        sys.exit(_change_achievements(session, appid, wanted))
    finally:
        session.close()


def _change_achievements(session, appid, wanted):
    """Returns an exit code; the line before a failure explains it."""
    stats = session.user_stats()
    if not stats:
        print("  Steam gave no access to the achievements of this game.", flush=True)
        return 3
    flag = ctypes.POINTER(ctypes.c_bool)
    request = _vcall(stats, 0, ctypes.c_bool)
    read = _vcall(stats, 6, ctypes.c_bool, ctypes.c_char_p, flag)
    unlock = _vcall(stats, 7, ctypes.c_bool, ctypes.c_char_p)
    lock = _vcall(stats, 8, ctypes.c_bool, ctypes.c_char_p)
    store = _vcall(stats, 10, ctypes.c_bool)

    def is_done(name):
        state = ctypes.c_bool(False)
        return bool(read(name.encode(), ctypes.byref(state))) and state.value == wanted[name]

    request()
    if session.wait_for(session.RECEIVED, appid, 20) != 1:
        print("  Steam did not send the achievements of this game.", flush=True)
        return 4
    guarded = protected(appid)
    changed = [name for name in wanted if name not in guarded and not is_done(name)
               and (unlock if wanted[name] else lock)(name.encode())]
    if changed:
        result = session.wait_for(session.STORED, appid, 30) if store() else 0
        if result is None:
            print("  Steam did not confirm the change. Refresh to see what it kept.", flush=True)
            return 5
        if result not in (1, 8):        # 8: Steam took some and put the others back
            print(f"  Steam did not save the change (result {result}).", flush=True)
            return 5
    done = [name for name in wanted if is_done(name)]
    for name in done:
        print(f"  {'unlocked' if wanted[name] else 'locked'}: {name}", flush=True)
    print(f"  Changed: {len(done)}/{len(wanted)}", flush=True)
    return 0
