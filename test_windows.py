"""Windows-only tests. Read captions exclusively from our own synthetic HWND."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


@unittest.skipUnless(os.name=='nt','Windows desktop integration')
class Win32Tests(unittest.TestCase):
    def test_native_caption_and_stop(self):
        from test_desktop import app
        import windows as win
        from windows import wt
        from journal import Journal
        new_window = win._function(win._user,'CreateWindowExW',wt.HWND,wt.DWORD,wt.LPCWSTR,
            wt.LPCWSTR,wt.DWORD,wt.INT,wt.INT,wt.INT,wt.INT,wt.HWND,wt.HMENU,wt.HINSTANCE,wt.LPVOID)
        change = win._function(win._user,'SetWindowTextW',wt.BOOL,wt.HWND,wt.LPCWSTR)
        destroy = win._function(win._user,'DestroyWindow',wt.BOOL,wt.HWND)
        hwnd = new_window(0,'STATIC','درس.pdf',0,0,0,100,100,None,None,None,None)
        self.assertTrue(hwnd)
        self.addCleanup(destroy,hwnd)
        journal = Journal(':memory:')
        self.addCleanup(journal.db.close)
        recorder = win.Recorder(journal)
        with patch.object(win,'foreground',return_value=hwnd), patch.object(win,'normal_desktop',return_value=True), patch.object(win.time,'time',return_value=100) as clock:
            self.assertFalse(recorder.recording)
            recorder.start()
            self.assertTrue(recorder.timer.isActive())
            clock.return_value = 102
            self.assertTrue(change(hwnd,'Tab 2'))
            recorder.poll()
            clock.return_value = 105
            with patch.object(win,'normal_desktop',return_value=False):
                recorder.poll()
            clock.return_value = 106
            recorder.stop()
            self.assertFalse(recorder.timer.isActive())
        self.assertEqual(list(journal.db.execute('SELECT title,finish-begin FROM periods')),
                         [('درس.pdf',2),('Tab 2',3)])

    def test_single_instance(self):
        from test_desktop import app
        import windows
        with TemporaryDirectory() as d:
            a,b = windows.Session(Path(d)),windows.Session(Path(d))
            self.assertTrue(a.acquire())
            try:
                if not a.server.isListening():
                    self.skipTest(a.server.errorString())
                win = unittest.mock.Mock()
                a.attach(win)
                self.assertFalse(b.acquire())
                for _ in range(10):
                    app.processEvents()
                    if win.reveal.called:
                        break
                win.reveal.assert_called_once()
            finally:
                a.close()
