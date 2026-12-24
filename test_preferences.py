import io
import os
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from test_desktop import app
from qt import W,Qt,C
from preferences import Options, Settings
from journal import Journal,midnight,demo_journal
from exporter import workbook
from window import Window


class Persistence(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'test.sqlite3'
        self.j = Journal(self.path,60)
        self.t = midnight(date(2026,2,8))

    def tearDown(self):
        self.j.db.close()

    def intervals(self):
        return list(self.j.db.execute('SELECT begin,finish FROM periods ORDER BY begin'))

    def test_no_short_record_even_temporarily(self):
        for length in (10,59):
            for i in range(length):
                self.j.observe(self.t+i,('Telegram','Private'))
                self.assertEqual(self.intervals(),[])
            self.j.stop(self.t+length)
            self.assertEqual(self.intervals(),[])
            self.t += length
        for i in range(60):
            self.j.observe(self.t+i,('Firefox','PDF'))
        self.assertEqual(self.intervals(),[])
        self.j.observe(self.t+60,('Firefox','Different'))
        self.assertEqual(self.intervals(),[(self.t,self.t+60)])
        self.j.stop(self.t+61)
        self.assertEqual(self.j.affected(),1)

    def test_threshold_suspend_and_new_setting(self):
        for i in range(40):
            self.j.observe(self.t+i,('a','tab'))
        self.j.minimum = 5
        self.j.observe(self.t+90,('a','tab'))
        self.j.observe(self.t+95,('a','tab'))
        self.assertEqual(self.intervals(),[(self.t+90,self.t+95)])
        with self.assertRaises(ValueError):
            self.j.erase_database()
        self.j.stop(self.t+96)
        self.assertEqual(self.intervals(),[(self.t+90,self.t+96)])

    def test_report_inclusive_and_trim(self):
        day = date(2026,2,8)
        stop = midnight(day+timedelta(days=3))
        self.j.append(self.t-90,stop+90,'a','tab')
        report = self.j.report(day,False,day+timedelta(days=2))
        self.assertEqual(len(report['days']),3)
        self.assertEqual(sum(r['seconds'] for r in report['rows']),stop-self.t)
        self.assertEqual(report['rows'][-1]['end'],'24:00:00')
        with self.assertRaises(ValueError):
            self.j.report(day,False,day-timedelta(days=1))
        self.j.erase(self.t,stop)
        self.assertEqual(self.intervals(),[(self.t-90,self.t),(stop,stop+90)])
        self.assertFalse(self.j.report(day,False,day+timedelta(days=2))['rows'])

    def test_hard_delete_and_reopen(self):
        for start,end in [(1,5),(5,12),(12,15),(15,15),(15,22),(22,30)]:
            self.j.append(start,end,'a','tab')
        self.assertEqual(self.j.affected(10,20),4)
        self.j.erase(10,20)
        self.j.db.close()
        self.j = Journal(self.path,30)
        self.assertEqual(self.intervals(),[(1,5),(5,10),(20,22),(22,30)])
        self.j.db.execute('CREATE TABLE sentinel(x)')
        self.j.erase_database()
        self.assertFalse(self.intervals())
        self.assertFalse(self.j.db.execute("SELECT name FROM sqlite_master WHERE name='sentinel'").fetchall())
        self.assertEqual(self.j.minimum,30)
        self.j.append(7,9,'a','new')
        self.assertEqual(self.j.affected(),1)


class Interface(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.dict(os.environ,XDG_CONFIG_HOME=tmp.name,LOCALAPPDATA=tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.win = Window(demo_journal(),None)
        self.win.show()
        app.processEvents()

    def tearDown(self):
        self.win.timer.stop()
        self.win.hide()
        self.win.journal.db.close()
        self.win.deleteLater()
        app.processEvents()

    def test_themes_language_and_export(self):
        w = self.win
        cfg = Settings(w)
        cfg.show()
        self.assertEqual(len(cfg.tiles.buttons()),15)
        for tile in cfg.tiles.buttons():
            tile.click()
            app.processEvents()
            self.assertGreaterEqual(tile.height(),70)
            self.assertFalse(cfg.auto.isChecked())
        cfg.tiles.buttons()[1].click()
        cfg.language.setCurrentIndex(1)
        cfg.minimum.setValue(60)
        cfg.commit()
        self.assertEqual(w.options.theme,'gold')
        self.assertEqual(w.tray.toggle.text(),'Start recording')
        self.assertEqual(w.layoutDirection(),Qt.LayoutDirection.LeftToRight)
        self.assertEqual(w.journal.minimum,60)
        w.options.save()
        self.assertEqual(w.options,Options.load())
        w.navigate(w.day-timedelta(days=9),False,w.day)
        self.assertEqual(len(w.data['days']),10)
        self.assertTrue(w.range_button.isChecked())
        end = w.day+timedelta(days=9)
        w.move_period(-1)
        w.move_period(1)
        self.assertEqual(w.through,end)
        w.query.setText('ChatGPT')
        self.assertTrue(w.visible_rows)
        self.assertTrue(all('ChatGPT' in r['title'] for r in w.visible_rows))
        with zipfile.ZipFile(io.BytesIO(workbook(w.visible_rows,w.data['days'],'en'))) as book:
            self.assertIn(b'Intervals',book.read('xl/workbook.xml'))
            self.assertNotIn(b'rightToLeft="1"',book.read('xl/worksheets/sheet1.xml'))
        w.daily.click()
        self.assertFalse(w.through)

    def test_font_controls(self):
        for lang, theme in [('fa','lagoon'), ('en','gold')]:
            self.win.apply_options(Options(language=lang,theme=theme))
            cfg = Settings(self.win)
            cfg.show()
            app.processEvents()
            self.assertLess(cfg.smaller.x(),cfg.font_size.x())
            self.assertLess(cfg.font_size.x(),cfg.larger.x())
            for control in (cfg.smaller,cfg.larger):
                self.assertGreaterEqual(control.height(),34)
                self.assertTrue(control.accessibleName())
            cfg.larger.click()
            self.assertEqual(cfg.font_size.value(),16)
            self.assertEqual(cfg.sample.font().pixelSize(),16)
            for _ in range(6):
                cfg.smaller.click()
            self.assertEqual(cfg.font_size.value(),13)
            self.assertFalse(cfg.smaller.isEnabled())
            cfg.font_size.setValue(19)
            self.assertFalse(cfg.larger.isEnabled())
            cfg.cancel.click()
            self.assertEqual(self.win.options.size,15)
            cfg = Settings(self.win)
            cfg.larger.click()
            cfg.save.click()
            self.assertEqual(self.win.options.size,16)

    def test_deletion_ui(self):
        w = self.win
        cfg = Settings(w)
        n = w.journal.affected()
        self.assertEqual(cfg.start.dateTime().toSecsSinceEpoch(),midnight(w.day))
        with patch.object(W.QMessageBox,'warning',return_value=W.QMessageBox.StandardButton.Cancel):
            cfg.delete(False)
        self.assertEqual(w.journal.affected(),n)
        cfg.start.setTime(C.QTime(9,0,0))
        cfg.end.setTime(C.QTime(9,0,9))
        with patch.object(W.QMessageBox,'warning',return_value=W.QMessageBox.StandardButton.Yes):
            cfg.delete(False)
        self.assertEqual(w.journal.affected(),n-1)
        self.assertEqual(w.total.text(),'04:52:21')
        with patch.object(W.QInputDialog,'getText',return_value=('no',True)):
            cfg.delete(True)
        self.assertEqual(w.journal.affected(),n-1)
        with patch.object(W.QInputDialog,'getText',return_value=('حذف',True)):
            cfg.delete(True)
        self.assertEqual(w.journal.affected(),0)
        self.assertEqual(w.model.rowCount(),0)
