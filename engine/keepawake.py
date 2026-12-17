"""Keep the computer from going to sleep while a task runs (1.2.7).

Written for this editor after the design of Save Garage's engine/keepawake.py by NotHGM
(https://github.com/NotHGM/save-garage, commits b6fc45fa, 8df26475; GPL-3.0): a GarlicSaves queue wait or a PS5 transfer
can take long, and a computer that sleeps meanwhile loses it (Save Garage #380). The display may still turn off.

  hold()     one more task wants the computer awake (counted)
  release()  that task is over; the last release lets the computer sleep again

Windows: SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED). That state belongs to the thread that set it, so
one thread of this module sets it, waits while anything is held, and clears it (ES_CONTINUOUS alone) before it ends.
macOS: `caffeinate -i -w <this pid>`; Linux: `systemd-inhibit --what=sleep ... sleep`, when there is one. Those programs
are this module's own children and are ended by their process handle on the last release, never by name. Nothing here
ever raises: a computer that cannot be kept awake works as before.
"""
import os, subprocess, sys, threading

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

_LOCK = threading.Lock()
_STATE = {'count': 0, 'wake': None, 'thread': None, 'proc': None, 'last': None}
# what the tests put in: a stand-in for kernel32 (SetThreadExecutionState), a Popen for the macOS/Linux helpers, the platform
KERNEL32 = None
POPEN = subprocess.Popen
PLATFORM = sys.platform


def _kernel32():
    if KERNEL32 is not None:
        return KERNEL32
    import ctypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.SetThreadExecutionState.argtypes = [ctypes.c_uint32]
    k.SetThreadExecutionState.restype = ctypes.c_uint32
    return k


def _windows_holder(wake):
    """The one thread that keeps Windows awake: sets the state, waits for the last release, clears it."""
    try:
        k = _kernel32()
        _STATE['last'] = k.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        wake.wait()
        k.SetThreadExecutionState(ES_CONTINUOUS)
    except Exception:
        pass


def _start():
    if PLATFORM == 'win32':
        wake = threading.Event()
        t = threading.Thread(target=_windows_holder, args=(wake,), daemon=True, name='keepawake')
        _STATE.update(wake=wake, thread=t)
        t.start()
        return
    if PLATFORM == 'darwin':
        cmd = ['caffeinate', '-i', '-w', str(os.getpid())]
    elif PLATFORM.startswith('linux'):
        cmd = ['systemd-inhibit', '--what=sleep', '--who=GTA VI Save Editor', '--why=A PS5 transfer or GarlicSaves job is running',
               '--mode=block', 'sleep', '86400']
    else:
        return
    try:
        _STATE['proc'] = POPEN(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:                   # no such program here: the computer may sleep, as before
        _STATE['proc'] = None


def _stop():
    wake, t, p = _STATE['wake'], _STATE['thread'], _STATE['proc']
    _STATE.update(wake=None, thread=None, proc=None)
    if wake is not None:
        wake.set()
        if t is not None:
            t.join(2)
    if p is not None:
        try:
            p.kill()                    # our own child, by its handle
            p.wait(5)
        except Exception:
            pass


def hold():
    try:
        with _LOCK:
            _STATE['count'] += 1
            if _STATE['count'] == 1:
                _start()
    except Exception:
        pass


def release():
    try:
        with _LOCK:
            if _STATE['count'] <= 0:
                return
            _STATE['count'] -= 1
            if _STATE['count'] == 0:
                _stop()
    except Exception:
        pass


def held():
    """How many tasks hold the computer awake now (for the tests and the log)."""
    return _STATE['count']
