"""Windows desktop integration. Only the visible foreground window is sampled."""
import ctypes
from ctypes import wintypes as wt
from pathlib import Path
import subprocess
import sys
import time
import winreg
from journal import identify
from qt import C
try:
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
except ImportError:
    from PyQt6.QtNetwork import QLocalServer, QLocalSocket


def _function(dll, name, result, *args):
    fn = getattr(dll,name)
    fn.restype = result
    fn.argtypes = args
    return fn


_user = ctypes.WinDLL('user32',use_last_error=True)
_kernel = ctypes.WinDLL('kernel32',use_last_error=True)
foreground = _function(_user,'GetForegroundWindow',wt.HWND)
_caption = _function(_user,'GetWindowTextW',ctypes.c_int,wt.HWND,wt.LPWSTR,ctypes.c_int)
_window_pid = _function(_user,'GetWindowThreadProcessId',wt.DWORD,wt.HWND,ctypes.POINTER(wt.DWORD))
_open = _function(_kernel,'OpenProcess',wt.HANDLE,wt.DWORD,wt.BOOL,wt.DWORD)
_image = _function(_kernel,'QueryFullProcessImageNameW',wt.BOOL,wt.HANDLE,wt.DWORD,wt.LPWSTR,ctypes.POINTER(wt.DWORD))
_close = _function(_kernel,'CloseHandle',wt.BOOL,wt.HANDLE)
_input_desktop = _function(_user,'OpenInputDesktop',wt.HANDLE,wt.DWORD,wt.BOOL,wt.DWORD)
_desktop_name = _function(_user,'GetUserObjectInformationW',wt.BOOL,wt.HANDLE,ctypes.c_int,
                          wt.LPVOID,wt.DWORD,ctypes.POINTER(wt.DWORD))
_close_desktop = _function(_user,'CloseDesktop',wt.BOOL,wt.HANDLE)
_desktop = _function(_user,'GetShellWindow',wt.HWND)

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
APP_NAME = 'Rooznegar'
ALIASES = {'chrome':'Chrome','msedge':'Edge','explorer':'File Explorer',
           'windowsterminal':'Windows Terminal','powershell':'PowerShell','pwsh':'PowerShell',
           'notepad':'Notepad','winword':'Word','excel':'Excel','acrord32':'Acrobat Reader',
           'acrobat':'Acrobat','rooznegar':'Rooznegar'}


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_QUERY_VALUE) as key:
            return bool(winreg.QueryValueEx(key,APP_NAME)[0])
    except OSError:
        # Restricted user profiles must still be able to open the dashboard.
        return False


def set_startup(enabled):
    command = [sys.executable]
    if not getattr(sys,'frozen',False):
        command.append(str(Path(__file__).with_name('main.py').resolve()))
    command.append('--tray')
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key,APP_NAME,0,winreg.REG_SZ,subprocess.list2cmdline(command))
        else:
            try:
                winreg.DeleteValue(key,APP_NAME)
            except FileNotFoundError:
                pass


def normal_desktop():
    handle = _input_desktop(0,False,0x0001)  # DESKTOP_READOBJECTS
    if not handle:
        return False
    try:
        name = ctypes.create_unicode_buffer(256)
        needed = wt.DWORD()
        return bool(_desktop_name(handle,2,name,ctypes.sizeof(name),ctypes.byref(needed))
                    and name.value.casefold()=='default')
    finally:
        _close_desktop(handle)


def window_info(hwnd):
    if not hwnd or hwnd==_desktop():
        return None
    pid = wt.DWORD()
    if not _window_pid(hwnd,ctypes.byref(pid)):
        return None
    title = ctypes.create_unicode_buffer(8192)
    if not _caption(hwnd,title,len(title)):
        return None
    process = _open(0x1000,False,pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return None
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = wt.DWORD(len(path))
        if not _image(process,0,path,ctypes.byref(size)):
            return None
        name = Path(path.value).stem
    finally:
        _close(process)
    if name.casefold() in {'lockapp','logonui','consent'}:
        return None
    return identify(ALIASES.get(name.casefold(),name),title.value)


def sample():
    if not normal_desktop():
        return None
    hwnd = foreground()
    item = window_info(hwnd)
    return item if hwnd == foreground() else None


class Recorder:
    def __init__(self,journal):
        self.journal = journal
        self.recording = False
        self.error = self.english_error = ''
        self.timer = C.QTimer()
        self.timer.setInterval(350)
        self.timer.timeout.connect(self.poll)

    def start(self):
        if not self.recording:
            self.error = self.english_error = ''
            self.recording = True
            self.timer.start()
            self.poll()

    def poll(self):
        if self.recording:
            try:
                self.journal.observe(int(time.time()),sample())
            except Exception as error:
                self.fail(error)

    def stop(self):
        self.timer.stop()
        if self.recording:
            self.recording = False
            try:
                self.journal.stop(int(time.time()))
            except Exception as error:
                self.fail(error)

    def fail(self,error):
        self.timer.stop()
        self.recording = False
        self.error = 'ثبت متوقف شد. '+str(error)
        self.english_error = 'Recording stopped. '+str(error)


class Session:
    """Keep one owner of the local journal. Second launches raise its window."""
    def __init__(self, directory):
        import hashlib
        self.lock = C.QLockFile(str(directory/'running.lock'))
        self.lock.setStaleLockTime(0)
        self.name = APP_NAME+'-'+hashlib.sha256(str(directory).encode()).hexdigest()[:24]
        self.server = QLocalServer()
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def acquire(self):
        if self.lock.tryLock(0):
            # Some restricted desktops disallow local IPC. Keep the database
            # locked and the first window usable even without relaunch support.
            self.server.listen(self.name)
            return True
        client = QLocalSocket()
        client.connectToServer(self.name)
        if not client.waitForConnected(2000):
            raise OSError(client.errorString())
        client.disconnectFromServer()
        return False

    def attach(self,window):
        def show_existing():
            while self.server.hasPendingConnections():
                socket = self.server.nextPendingConnection()
                socket.close()
                socket.deleteLater()
            window.reveal()
        self.server.newConnection.connect(show_existing)
        if self.server.hasPendingConnections():
            show_existing()

    def close(self):
        self.server.close()
        self.lock.unlock()
