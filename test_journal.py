import unittest
from datetime import date, timedelta
import io
import zipfile
from journal import days_for, identify, midnight, Journal
from exporter import workbook


class Tests(unittest.TestCase):
    def setUp(self):
        self.j = Journal(':memory:')
        self.d = date(2026, 12, 20)
        self.t = midnight(self.d)

    def tearDown(self):
        self.j.db.close()

    def rows(self, day=None):
        return self.j.report(day or self.d, False)['rows']

    def test_transitions(self):
        values = [('Firefox', 'ChatGPT')]*3600 + [('Telegram','Telegram')]*10 + [('Konsole','bash')]*7190
        for i, item in enumerate(values):
            self.j.observe(self.t+i, item)
        self.j.stop(self.t+10800)
        self.assertEqual([r['seconds'] for r in self.rows()], [3600,10,7190])

    def test_titles_and_suspend(self):
        for i, title in [(0,'A'),(1,'B'),(3,'B'),(100,'B'),(102,'B')]:
            self.j.observe(self.t+i, identify('org.mozilla.firefox',title))
        self.j.stop(self.t+103)
        a,b,c = self.rows()
        self.assertEqual([a['seconds'],b['seconds'],c['seconds']], [1,2,3])
        self.assertEqual(a['color'],b['color'])

    def test_live_split(self):
        for i in range(-2,4):
            self.j.observe(self.t+i, ('Okular','a.pdf'))
        self.assertEqual(self.rows()[0]['seconds'], 3)
        self.assertEqual(self.rows(self.d-timedelta(days=1))[0]['end'],'24:00:00')
        self.j.stop(self.t+4)
        self.assertEqual(self.rows()[0]['seconds'],4)
        self.assertEqual(days_for(self.d,True)[0].weekday(),5)

    def test_week(self):
        sat=days_for(self.d,True)[0]
        a,b=midnight(sat),midnight(sat+timedelta(days=7))
        self.j.append(a-100,b+100,'Okular','=not_a_formula')
        report=self.j.report(self.d,True)
        self.assertEqual(len(report['rows']),7)
        self.assertEqual(sum(r['seconds'] for r in report['rows']),b-a)
        with zipfile.ZipFile(io.BytesIO(workbook(**report))) as z:
            self.assertIsNone(z.testzip())
            for i in range(1,4):
                xml=z.read(f'xl/worksheets/sheet{i}.xml')
                self.assertIn(b'SUBTOTAL(109,',xml)
                self.assertIn(b'<autoFilter ',xml)
                self.assertNotIn(b'not_a_formula',xml)

if __name__=='__main__':
    unittest.main()
