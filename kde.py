from pathlib import Path
from time import time
import tempfile
import dbus
import dbus.service
from gi.repository import GLib
from journal import identify

KWIN = 'org.kde.KWin'
SCRIPTING = 'org.kde.kwin.Scripting'
PLUGIN = 'local.rooznegar.focus'
SCREENSAVER = 'org.freedesktop.ScreenSaver'


class Recorder(dbus.service.Object):
    def __init__(self, bus, journal, directory):
        super().__init__(bus, '/Journal')
        self.bus = bus
        self.journal = journal
        self.directory = directory
        self.recording = self.locked = False
        self.error = self.english_error = ''
        self.owner = ''
        self.pulse = 0
        self.show_window = None
        bus.add_signal_receiver(self.lock_changed, signal_name='ActiveChanged',
                                dbus_interface=SCREENSAVER, bus_name=SCREENSAVER)
        GLib.timeout_add(2000, self.check_signal)

    @dbus.service.method('local.rooznegar.Journal', in_signature='', out_signature='')
    def Show(self):
        if self.show_window:
            self.show_window()

    def lock_changed(self, active):
        self.locked = bool(active)
        if active:
            self.journal.stop(int(time()))

    @dbus.service.method('local.rooznegar.Journal', in_signature='ss', out_signature='',
                         sender_keyword='sender')
    def Focus(self, resource, title, sender=None):
        if not self.recording or sender != self.owner:
            return
        self.pulse = int(time())
        item = None if self.locked or not (resource or title) else identify(str(resource), str(title))
        try:
            self.journal.observe(self.pulse, item)
        except Exception as err:
            self.recording = False
            self.english_error = 'Could not save recording. Check available storage. '+str(err)
            self.error = 'ذخیره‌سازی متوقف شد. فضای دیسک را بررسی کنید. ' + str(err)
            GLib.idle_add(self.unload)

    def check_signal(self):
        if self.recording and (int(time()) - self.pulse > 6):
            self.stop()
            self.english_error = 'Lost contact with KWin. Check Plasma and restart recording.'
            self.error = 'ارتباط با KWin قطع شد. پس از بررسی نشست Plasma، ثبت را دوباره روشن کنید.'
        return True

    def call(self, method, signature='', args=(), path='/Scripting', interface=SCRIPTING):
        return self.bus.call_blocking(KWIN, path, interface, method, signature, args, timeout=4)

    def unload(self):
        try:
            self.call('unloadScript', 's', (PLUGIN,))
        except dbus.DBusException as err:
            self.english_error = 'Could not unload the KWin script. '+str(err)
            self.error = 'خطا در غیرفعال کردن اسکریپت KWin. ' + str(err)

    def start(self):
        if self.recording:
            return
        self.error = self.english_error = ''
        try:
            self.owner = self.bus.get_name_owner(KWIN)
            try:
                self.locked = bool(self.bus.call_blocking(SCREENSAVER, '/ScreenSaver',
                                   SCREENSAVER, 'GetActive', '', (), timeout=1))
            except dbus.DBusException:
                self.locked = False
            if self.call('isScriptLoaded', 's', (PLUGIN,)):
                self.unload()
            source = Path(__file__).with_name('focus.js').read_text(encoding='utf8')
            with tempfile.NamedTemporaryFile('w', suffix='.js', dir=self.directory, encoding='utf8') as script:
                script.write(source.replace('__DESTINATION__', self.bus.get_unique_name()))
                script.flush()
                sid = self.call('loadScript', 'ss', (script.name, PLUGIN))
                if sid < 0:
                    raise RuntimeError('KWin script could not be loaded')
                self.pulse = int(time())
                self.recording = True
                # The exported object path changed between Plasma 5 and 6.
                try:
                    self.call('run', path=f'/Scripting/Script{sid}', interface='org.kde.kwin.Script')
                except dbus.DBusException as err:
                    if err.get_dbus_name().split('.')[-1] not in ('UnknownObject', 'UnknownMethod'):
                        raise
                    self.call('run', path=f'/{sid}', interface='org.kde.kwin.Script')
        except Exception as err:
            self.stop()
            self.english_error = 'Could not start recording. Run inside KDE Plasma. '+str(err)
            self.error = 'شروع ثبت ممکن نشد. برنامه را در نشست KDE Plasma اجرا کنید. ' + str(err)

    def stop(self):
        if self.recording:
            self.recording = False
            try:
                self.journal.stop(int(time()))
            finally:
                self.unload()
