"""Run only under dbus-run-session on Linux. Never touches the real desktop."""
import os
import sys
from pathlib import Path
import subprocess
import tempfile



def fake(version):
    import dbus
    import dbus.service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    DBusGMainLoop(set_as_default=True)
    bus=dbus.SessionBus()
    class Script(dbus.service.Object):
        @dbus.service.method('org.kde.kwin.Script')
        def run(self):
            self.focus('Firefox','ChatGPT')
            GLib.timeout_add(1200,self.focus,'Firefox','Telegram Web')
        def focus(self,a,b):
            bus.call_async(self.destination,'/Journal','local.rooznegar.Journal','Focus','ss',(a,b),
                           lambda:None,lambda err:print(err,file=sys.stderr))
            return False
    class Scripts(dbus.service.Object):
        loaded=False
        @dbus.service.method('org.kde.kwin.Scripting',in_signature='ss',out_signature='i')
        def loadScript(self,path,plugin):
            source=Path(str(path)).read_text()
            script.destination=source.split('callDBus("')[1].split('"')[0]
            self.loaded=True
            return 7
        @dbus.service.method('org.kde.kwin.Scripting',in_signature='s',out_signature='b')
        def isScriptLoaded(self,plugin):
            return self.loaded
        @dbus.service.method('org.kde.kwin.Scripting',in_signature='s',out_signature='b')
        def unloadScript(self,plugin):
            self.loaded=False
            return True
    name=dbus.service.BusName('org.kde.KWin',bus,do_not_queue=True)
    scripts=Scripts(bus,'/Scripting')
    script=Script(bus,'/Scripting/Script7' if version=='6' else '/7')
    print('ready',flush=True)
    GLib.MainLoop().run()



def exercise():
    from qt import C, W
    import main
    from window import Window
    original = Window.__init__
    passed = []
    def init(win,*args):
        original(win,*args)
        def start():
            win.toggle()
            print('start',win.recorder.recording,win.recorder.error,flush=True)
            win.hide()
            C.QTimer.singleShot(2600,stop)
        def stop():
            win.toggle()
            win.reveal()
            passed.extend(row['title'] for row in win.data['rows'])
            W.QApplication.quit()
        C.QTimer.singleShot(100,start)
    Window.__init__ = init
    sys.argv = [sys.argv[0]]
    main.main()
    assert passed == ['ChatGPT','Telegram Web'],passed


if __name__=='__main__':
    if os.environ.get('ROOZNEGAR_TEST_BUS')!='1':
        sys.exit('Use an isolated dbus-run-session as described in README.md')
    if sys.argv[-1] in ('5','6'):
        fake(sys.argv[-1])
    elif sys.argv[-1]=='desktop':
        exercise()
    else:
        for version in ['5','6']:
            with tempfile.TemporaryDirectory() as tmp:
                env=dict(os.environ,XDG_DATA_HOME=tmp,XDG_CONFIG_HOME=tmp,QT_QPA_PLATFORM='offscreen')
                cmd=[sys.executable,'-B',__file__]
                mock=subprocess.Popen(cmd+[version],stdout=subprocess.PIPE,text=True,env=env)
                try:
                    assert mock.stdout.readline().strip()=='ready'
                    subprocess.run(cmd+['desktop'],check=True,timeout=15,env=env)
                    print('Plasma',version,'mock passed')
                finally:
                    mock.terminate()
                    mock.wait()
                    mock.stdout.close()
