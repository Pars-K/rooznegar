"""Tray behavior, session startup and local desktop integration."""
import os
from pathlib import Path
import sys
from qt import C, G, W, Qt

APP_ID = 'local.rooznegar.App'


def data_directory():
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()/'AppData/Local')/'Rooznegar'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'rooznegar'


def startup_enabled():
    if sys.platform == 'win32':
        from windows import startup_enabled as enabled
        return enabled()
    return startup_path().exists()


def startup_path():
    home = os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config'
    return Path(home)/'autostart'/(APP_ID+'.desktop')


def set_startup(enabled):
    if sys.platform == 'win32':
        from windows import set_startup as update
        return update(enabled)
    target = startup_path()
    if not enabled:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    entry = Path(__file__).resolve().with_name('main.py')
    def quote(value):
        return '"' + ''.join(('\\\\' if c in '"$\x60\\' else '') +
                             ('%%' if c == '%' else c) for c in str(value)) + '"'
    command = '/usr/bin/rooznegar' if str(entry)=='/usr/share/rooznegar/main.py' else (
        quote(sys.executable)+' '+quote(entry))
    target.write_text(f"""[Desktop Entry]
Type=Application
Name=Rooznegar
Exec={command} --tray
Icon=rooznegar
Terminal=false
X-KDE-autostart-after=panel
""", encoding='utf8')


def app_icon(active):
    pix = G.QPixmap(96,96)
    pix.fill(Qt.GlobalColor.transparent)
    p = G.QPainter(pix)
    p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(G.QColor('#008570' if active else '#566779'))
    p.drawRoundedRect(2,2,92,92,27,27)
    pen = G.QPen(G.QColor('#ffffff'),8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for x,h in [(24,10),(40,24),(56,17),(72,7)]:
        p.drawLine(x,48-h,x,48+h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(G.QColor('#cbff86' if active else '#c9d3d9'))
    p.drawEllipse(64,12,16,16)
    p.end()
    return G.QIcon(pix)


class Tray(C.QObject):
    def __init__(self, window, demo):
        super().__init__(window)
        self.window = window
        self.icons = [app_icon(False), app_icon(True)]
        self.menu = W.QMenu(window)
        self.toggle = self.menu.addAction('روشن کردن ثبت', window.toggle)
        self.toggle.setEnabled(not demo)
        self.show_report = self.menu.addAction('نمایش گزارش', window.reveal)
        self.settings = self.menu.addAction('تنظیمات',window.settings)
        self.menu.addSeparator()
        self.autostart = self.menu.addAction('اجرا هنگام ورود به دسکتاپ')
        self.autostart.setCheckable(True)
        self.autostart.setChecked(startup_enabled())
        self.autostart.setEnabled(not demo)
        self.autostart.triggered.connect(self.change_startup)
        self.menu.addSeparator()
        self.quit_action = self.menu.addAction('توقف و خروج', W.QApplication.quit)
        self.icon = W.QSystemTrayIcon(self.icons[0],self)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self.activate)
        self.status(False)
        if not demo:
            self.icon.show()

    def available(self):
        return self.icon.isVisible() and W.QSystemTrayIcon.isSystemTrayAvailable()

    def change_startup(self, checked):
        try:
            set_startup(checked)
        except OSError as error:
            self.autostart.setChecked(startup_enabled())
            W.QMessageBox.warning(self.window,self.window.windowTitle(), str(error))

    def activate(self, reason):
        if reason == W.QSystemTrayIcon.ActivationReason.Trigger:
            self.window.toggle()
        elif reason == W.QSystemTrayIcon.ActivationReason.MiddleClick:
            self.window.reveal()

    def status(self, active):
        self.icon.setIcon(self.icons[int(active)])
        tr = self.window.options.tr
        self.show_report.setText(tr('نمایش گزارش','Show report'))
        self.settings.setText(tr('تنظیمات','Settings'))
        self.autostart.setChecked(startup_enabled())
        self.autostart.setText(tr('اجرا هنگام ورود به دسکتاپ','Launch at login'))
        self.quit_action.setText(tr('توقف و خروج','Stop and quit'))
        state = tr('ثبت روشن است','Recording') if active else tr('ثبت خاموش است','Recording off')
        self.icon.setToolTip(tr(f'روزنگار • {state}\nکلیک برای تغییر وضعیت، راست‌کلیک برای منو',
                                f'Rooznegar • {state}\nClick to toggle recording, right-click for menu'))
        self.menu.setLayoutDirection(self.window.layoutDirection())
        self.toggle.setText(tr('خاموش کردن ثبت','Stop recording') if active else tr('روشن کردن ثبت','Start recording'))
        self.window.setWindowIcon(self.icons[int(active)])
