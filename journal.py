"""SQLite journal and local calendar boundaries for the desktop client."""
from datetime import date, datetime, timedelta
from pathlib import Path
import hashlib
import colorsys
import sqlite3

KNOWN = {
    'firefox': ('Firefox', '#E97835'), 'firefox-esr': ('Firefox', '#E97835'),
    'telegramdesktop': ('Telegram', '#308EDB'), 'telegram': ('Telegram', '#308EDB'),
    'konsole': ('Konsole', '#7658C9'), 'okular': ('Okular', '#159C89'),
    'code': ('VS Code', '#4768CF'), 'dolphin': ('Dolphin', '#BD8C20'),
    'google-chrome': ('Chrome', '#DA5879'), 'chromium': ('Chromium', '#3C77CB'),
    'kate': ('Kate', '#AC56AD'),
}
PALETTE = dict(KNOWN.values())


def identify(resource, title):
    key = resource.strip().lower().split('.')[-1]
    app = KNOWN[key][0] if key in KNOWN else resource.strip() or 'ناشناس'
    return app, title.strip() or 'بدون عنوان'


def color(app):
    if app in PALETTE:
        return PALETTE[app]
    hue = int(hashlib.sha256(app.encode()).hexdigest()[:6], 16) / 0x1000000
    return '#' + ''.join('%02X' % round(c * 255) for c in colorsys.hls_to_rgb(hue, .43, .54))


def midnight(day):
    return int(datetime.combine(day, datetime.min.time()).timestamp())


def days_for(day, weekly, through=None, week_start=5):
    if through is not None:
        if through < day:
            raise ValueError('End date precedes start date')
        return [day + timedelta(days=i) for i in range((through-day).days+1)]
    if weekly:
        day -= timedelta(days=(day.weekday() - week_start) % 7)
    return [day + timedelta(days=i) for i in range(7 if weekly else 1)]


def clock(epoch):
    return datetime.fromtimestamp(epoch).strftime('%H:%M:%S')


class Journal:
    def __init__(self, path, minimum=1):
        self.path = path
        self.minimum = minimum
        self.pending = None
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS periods(
                id INTEGER PRIMARY KEY, begin INTEGER NOT NULL,
                finish INTEGER NOT NULL, app TEXT NOT NULL, title TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS by_end ON periods(finish);
        """)
        self.current = None
        self.last = None
        self.saved = None

    def append(self, start, end, app, title):
        with self.db:
            return self.db.execute('INSERT INTO periods(begin,finish,app,title) VALUES(?,?,?,?)',
                                   (start, end, app, title)).lastrowid

    def observe(self, now, item):
        # Do not bridge suspend, a missing KWin heartbeat or a clock jump.
        if self.last is not None and not 0 <= now - self.last <= 5:
            self.close_period(self.last)
        if self.pending and self.pending[1] != item:
            self.close_period(now)
        if item and not self.pending:
            self.pending = (now, item, self.minimum)
        self.last = now
        self.qualify(now)
        if self.current and now - self.saved >= 10:
            self.save(now)

    def qualify(self, now):
        if self.pending and not self.current:
            start, item, minimum = self.pending
            if now - start >= minimum:
                self.current = (self.append(start, now, *item), item)
                self.saved = now

    def save(self, now):
        with self.db:
            self.db.execute('UPDATE periods SET finish=? WHERE id=?', (now, self.current[0]))
        self.saved = now

    def close_period(self, now):
        self.qualify(now)
        if self.current:
            self.save(now)
            self.current = None
        self.pending = None
        self.last = None

    def stop(self, now):
        if self.last is not None:
            self.close_period(now if 0 <= now - self.last <= 5 else self.last)

    def affected(self, start=None, end=None):
        if start is None and end is None:
            return self.db.execute('SELECT count(*) FROM periods').fetchone()[0]
        if start is None or end is None or start >= end:
            raise ValueError('Choose a positive time span')
        return self.db.execute(
            'SELECT count(*) FROM periods WHERE begin<? AND (finish>? OR begin>=?)',
            (end,start,start)).fetchone()[0]

    def erase(self, start, end):
        """Subtract the half-open interval [start, end) in a single transaction."""
        if self.pending or start >= end:
            raise ValueError('Stop recording and select a valid range')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            # Split intervals that enclose the entire cut. Trim both edges otherwise.
            self.db.execute('''INSERT INTO periods(begin,finish,app,title)
                SELECT ?,finish,app,title FROM periods WHERE begin<? AND finish>?''',
                (end,start,end))
            self.db.execute('DELETE FROM periods WHERE begin>=? AND begin<? AND finish<=?',
                            (start,end,end))
            self.db.execute('UPDATE periods SET finish=? WHERE begin<? AND finish>?',
                            (start,start,start))
            self.db.execute('UPDATE periods SET begin=? WHERE begin>=? AND begin<?',
                            (end,start,end))

    def erase_database(self):
        """Remove the local database and open a fresh, empty journal."""
        if self.pending:
            raise ValueError('Stop recording before deleting the database')
        path, minimum = self.path, self.minimum
        self.db.close()
        try:
            if str(path) != ':memory:':
                Path(path).unlink()
        finally:
            self.__init__(path, minimum)

    def is_live(self, row):
        return self.current is not None and row['record_id'] == self.current[0]

    def delete_row(self, row):
        """Delete only the selected local-day slice, even for overlapping records."""
        rid = row['record_id']
        if self.is_live(row):
            return False
        day = date.fromisoformat(row['day'])
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            record = self.db.execute(
                'SELECT begin,finish,app,title FROM periods WHERE id=?', (rid,)).fetchone()
            if not record:
                return False
            start, end, app, title = record
            a = max(start, midnight(day))
            b = min(end, midnight(day+timedelta(days=1)))
            if a >= b or (a,b,app,title) != (row['begin_ts'],row['end_ts'],row['app'],row['title']):
                return False
            if start < a:
                self.db.execute('UPDATE periods SET finish=? WHERE id=?',(a,rid))
                if b < end:
                    self.db.execute('INSERT INTO periods(begin,finish,app,title) VALUES(?,?,?,?)',
                                    (b,end,app,title))
            elif b < end:
                self.db.execute('UPDATE periods SET begin=? WHERE id=?',(b,rid))
            else:
                self.db.execute('DELETE FROM periods WHERE id=?',(rid,))
        return True

    def report(self, day, weekly, through=None, week_start=5):
        days = days_for(day, weekly, through, week_start)
        first, last = midnight(days[0]), midnight(days[-1] + timedelta(days=1))
        records = self.db.execute(
            'SELECT id,begin,finish,app,title FROM periods WHERE (finish>=? OR id=?) AND begin<? ORDER BY begin,id',
            (first, self.current[0] if self.current else -1, last))
        rows = []
        for rid, start, end, app, title in records:
            if self.current and rid == self.current[0]:
                end = self.last
            start, end = max(start, first), min(end, last)
            while start < end:
                local = date.fromtimestamp(start)
                boundary = midnight(local + timedelta(days=1))
                finish = min(end, boundary)
                rows.append(dict(id=f'{rid}-{local}',record_id=rid,begin_ts=start,end_ts=finish,
                                 day=str(local), start=clock(start),
                                 end='24:00:00' if finish == boundary else clock(finish),
                                 seconds=finish-start, app=app, title=title, color=color(app)))
                start = finish
        return dict(days=list(map(str, days)), rows=rows)


def demo_journal():
    journal = Journal(':memory:')
    today = date.today()
    for n in range(14):
        t = midnight(today - timedelta(days=n)) + 8*3600 + n%3*1200
        entries = [
            ('Firefox', 'ChatGPT — Mozilla Firefox', 3600),
            ('Telegram', 'Telegram', 10),
            ('Konsole', 'projects — bash — Konsole', 7190),
            ('Okular', 'Probability & Statistics.pdf — Okular', 1960),
            ('Firefox', 'Telegram Web — Mozilla Firefox', 422),
            ('Firefox', 'ChatGPT — Mozilla Firefox', 842),
            ('Okular', 'Lecture 04.pdf — Okular', 1878),
            ('Konsole', 'analysis — python — Konsole', 1124),
            ('Firefox', 'KDE Community — Mozilla Firefox', 525),
        ]
        for app, title, length in entries[:9 - n%4]:
            seconds = length if not n else int(length * (.52 + (n*7 % 11)/10))
            journal.append(t, t+seconds, app, title)
            t += seconds
            if title.startswith('Probability'):
                t += 3600
    return journal
