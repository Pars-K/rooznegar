"""Rooznegar desktop entry point. No HTTP server or browser."""
import argparse
import os
import signal
import sys
from qt import C, W, Qt
from journal import Journal, demo_journal
from shell import APP_ID, data_directory
from window import Window
from preferences import Options


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--tray', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    app = W.QApplication([sys.argv[0]])
    app.setApplicationName('Rooznegar')
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)
    app.setLayoutDirection(Options.load().tr(Qt.LayoutDirection.RightToLeft,Qt.LayoutDirection.LeftToRight))
    if hasattr(app, 'setFallbackSessionManagementEnabled'):
        app.setFallbackSessionManagementEnabled(False)
    recorder = None
    session = None
    if args.demo:
        journal = demo_journal()
    elif sys.platform == 'win32':
        from windows import Recorder, Session
        directory = data_directory()
        directory.mkdir(parents=True,exist_ok=True)
        session = Session(directory)
        if not session.acquire():
            return 0
        journal = Journal(directory/'activity.sqlite3')
        recorder = Recorder(journal)
    else:
        import dbus
        from dbus.mainloop.glib import DBusGMainLoop
        from gi.repository import GLib
        from kde import Recorder
        DBusGMainLoop(set_as_default=True)
        bus = dbus.SessionBus()
        if bus.request_name(APP_ID, dbus.bus.NAME_FLAG_DO_NOT_QUEUE) != dbus.bus.REQUEST_NAME_REPLY_PRIMARY_OWNER:
            bus.call_blocking(APP_ID, '/Journal', 'local.rooznegar.Journal','Show','',(),timeout=4)
            return 0
        directory = data_directory()
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        journal = Journal(directory/'activity.sqlite3')
        recorder = Recorder(bus, journal, directory)
        # Qt on Linux normally dispatches GLib. Also support non-GLib dispatchers.
        context = GLib.MainContext.default()
        def process_bus():
            for _ in range(20):
                if not context.pending():
                    break
                context.iteration(False)
        pump = C.QTimer(app)
        pump.timeout.connect(process_bus)
        pump.start(200)

    window = Window(journal,recorder)
    if session:
        session.attach(window)
    elif recorder:
        recorder.show_window = window.reveal
    if args.tray and recorder:
        def fallback():
            if not window.tray.available():
                window.reveal()
        C.QTimer.singleShot(6000, fallback)
    else:
        window.show()

    def shutdown():
        window.tray.icon.hide()
        if recorder:
            recorder.stop()
        journal.db.close()
        if session:
            session.close()

    app.aboutToQuit.connect(shutdown)
    for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal,"SIGHUP",signal.SIGTERM)):
        signal.signal(sig, lambda *_: app.quit())
    return app.exec()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        app = W.QApplication.instance() or W.QApplication([])
        W.QMessageBox.critical(None, 'Rooznegar', Options.load().tr('خطا در اجرای روزنگار','Could not start Rooznegar')+'\n'+str(error))
        sys.exit(1)
