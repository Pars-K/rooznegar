import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile
from qt import C, W, Qt
from journal import demo_journal
from shell import startup_path
from window import Window

app = W.QApplication.instance() or W.QApplication([])
app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
app.setQuitOnLastWindowClosed(False)


class Desktop(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = patch.dict(os.environ,XDG_CONFIG_HOME=self.tmp.name,LOCALAPPDATA=self.tmp.name)
        config.start()
        self.addCleanup(config.stop)
        self.journal = demo_journal()
        self.win = Window(self.journal,None)
        self.win.show()
        app.processEvents()

    def tearDown(self):
        self.win.timer.stop()
        self.win.hide()
        self.win.deleteLater()
        app.processEvents()
        self.journal.db.close()

    def test_dashboard(self):
        w = self.win
        self.assertEqual(w.model.rowCount(),9)
        self.assertEqual(w.total.text(),'04:52:31')
        if os.getenv('ROOZNEGAR_PREVIEW'):
            w.grab().save(os.environ['ROOZNEGAR_PREVIEW']+'/desktop.png')
        w.all.click()
        self.assertEqual(w.total.text(),'00:00:00')
        tree = w.tree
        item = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
                    if tree.topLevelItem(i).text(0)=='Telegram')
        item.setCheckState(0,Qt.CheckState.Checked)
        app.processEvents()
        self.assertEqual(w.total.text(),'00:00:10')
        dest = str(Path(self.tmp.name)/'report.xlsx')
        with patch.object(W.QFileDialog,'getSaveFileName',return_value=(dest,'')):
            w.export()
        w.statusBar().clearMessage()
        w.statusBar().hide()
        with zipfile.ZipFile(dest) as archive:
            text = archive.read('xl/sharedStrings.xml')
            self.assertIn(b'Telegram',text)
            self.assertNotIn(b'Firefox',text)
        w.reset()
        w.query.setText('ChatGPT')
        w.tabs.setCurrentIndex(1)
        self.assertEqual(w.model.rowCount(),1)
        self.assertEqual(w.total.text(),'01:14:02')
        w.reset()
        w.week.click()
        w.tabs.setCurrentIndex(2)
        w.sort(3)
        self.assertEqual(len(w.data['days']),7)
        self.assertEqual(w.model.rowCount(),4)
        self.assertEqual(w.model.rows[0]['app'],'Telegram')
        app.processEvents()
        if os.getenv('ROOZNEGAR_PREVIEW'):
            w.grab().save(os.environ['ROOZNEGAR_PREVIEW']+'/week.png')
        w.chart.picked.emit(w.data['days'][0])
        self.assertFalse(w.weekly)
        w.move_period(200)
        self.assertFalse(w.save.isEnabled())

    def test_tray(self):
        class Recorder:
            recording = False
            error = ''
            def start(self):
                self.recording = True
            def stop(self):
                self.recording = False
        w = self.win
        w.recorder = Recorder()
        w.tray.toggle.setEnabled(True)
        w.tray.activate(W.QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(w.recorder.recording)
        with patch.object(w.tray,'available',return_value=True):
            w.close()
            self.assertFalse(w.isVisible())
            self.assertTrue(w.recorder.recording)
            w.tray.toggle.trigger()
            self.assertFalse(w.recorder.recording)
            w.reveal()
            self.assertTrue(w.isVisible())
        if os.name == 'nt':
            with patch('windows.winreg.CreateKeyEx') as key, patch('windows.winreg.SetValueEx') as enable, patch('windows.winreg.DeleteValue') as disable:
                w.tray.change_startup(True)
                self.assertIn('--tray',enable.call_args.args[-1])
                w.tray.change_startup(False)
                disable.assert_called_once()
        else:
            w.tray.change_startup(True)
            self.assertIn('--tray',startup_path().read_text())
            w.tray.change_startup(False)
            self.assertFalse(startup_path().exists())


if __name__ == '__main__':
    unittest.main()
