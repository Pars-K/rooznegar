from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch
from test_desktop import app
from window import Window
from qt import C, G, W, Qt
from journal import Journal, demo_journal, midnight


class RowDeletion(TestCase):
    def setUp(self):
        self.j = demo_journal()
        self.w = Window(self.j,None)
        self.w.show()
        app.processEvents()

    def tearDown(self):
        self.w.timer.stop()
        self.w.hide()
        self.w.deleteLater()
        app.processEvents()
        self.j.db.close()

    def test_selection_after_filter_sort_and_reload(self):
        w = self.w
        w.query.setText('ChatGPT')
        self.assertEqual(len(w.model.rows),2)
        app.processEvents()
        point = C.QPointF(w.table.visualRect(w.model.index(0,1)).center())
        mouse = Qt.MouseButton
        for event,buttons in [(C.QEvent.Type.MouseButtonPress,mouse.LeftButton),
                              (C.QEvent.Type.MouseButtonRelease,mouse.NoButton)]:
            app.sendEvent(w.table.viewport(),G.QMouseEvent(event,point,point,mouse.LeftButton,
                                                          buttons,Qt.KeyboardModifier.NoModifier))
        chosen = w.selected_row()
        self.assertIsNotNone(chosen)
        w.sort(w.model.cols.index('seconds'))
        w.reload(force=True)
        self.assertEqual(w.selected_row(),chosen)
        self.assertTrue(w.delete_button.isEnabled())
        with patch.object(W.QMessageBox,'exec',return_value=0):
            w.delete_button.click()
        self.assertEqual(len(w.model.rows),2)
        def approve(box):
            for b in box.buttons():
                if box.buttonRole(b)==W.QMessageBox.ButtonRole.DestructiveRole:
                    b.click()
                    return 0
            raise AssertionError('Missing delete button')
        with patch.object(W.QMessageBox,'exec',approve):
            w.delete_button.click()
        self.assertEqual(len(w.model.rows),1)
        self.assertNotEqual(w.model.rows[0]['id'],chosen['id'])
        self.assertEqual(w.total.text(),'00:14:02')
        self.assertFalse(w.delete_button.isEnabled())
        w.reset()
        self.assertEqual(w.model.rowCount(),8)
        w.tabs.setCurrentIndex(2)
        w.table.selectRow(0)
        self.assertFalse(w.delete_key.isEnabled())
        self.assertTrue(w.delete_button.isHidden())

    def test_identical_times_and_midnight(self):
        j = Journal(':memory:')
        self.addCleanup(j.db.close)
        d = date(2026,2,7)
        t = midnight(d)
        end = midnight(d+timedelta(days=1))
        j.append(t-30,end+40,'Firefox','One')
        j.append(t,end,'Firefox','Two')
        one,two = j.report(d,False)['rows']
        self.assertTrue(j.delete_row(one))
        self.assertFalse(j.delete_row(one))
        self.assertEqual(j.report(d,False)['rows'],[two])
        self.assertEqual(j.report(d-timedelta(days=1),False)['rows'][0]['seconds'],30)
        self.assertEqual(j.report(d+timedelta(days=1),False)['rows'][0]['seconds'],40)

    def test_live_and_stale(self):
        t = midnight(date.today())+5
        self.j.observe(t,('Firefox','Testing'))
        self.j.observe(t+2,('Firefox','Testing'))
        row = self.j.report(date.today(),False)['rows'][0]
        self.assertFalse(self.j.delete_row(row))
        self.j.stop(t+10)
        self.assertTrue(self.j.delete_row(row))
        self.assertEqual(len(self.j.report(date.today(),False)['rows']),9)
