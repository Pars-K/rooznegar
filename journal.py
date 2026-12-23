"""SQLite journal and local calendar boundaries for the desktop client."""
from datetime import date, datetime, timedelta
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


def days_for(day, weekly):
    if weekly:
        day -= timedelta(days=(day.weekday() + 2) % 7)
    return [day + timedelta(days=i) for i in range(7 if weekly else 1)]


def clock(epoch):
    return datetime.fromtimestamp(epoch).strftime('%H:%M:%S')


class Journal:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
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
        if self.current and self.current[1] != item:
            self.close_period(now)
        if item and not self.current:
            self.current = (self.append(now, now, *item), item)
            self.saved = now
        self.last = now
        if self.current and now - self.saved >= 10:
            self.save(now)

    def save(self, now):
        with self.db:
            self.db.execute('UPDATE periods SET finish=? WHERE id=?', (now, self.current[0]))
        self.saved = now

    def close_period(self, now):
        if self.current:
            self.save(now)
            self.current = None
        self.last = None

    def stop(self, now):
        if self.last is not None:
            self.close_period(now if 0 <= now - self.last <= 5 else self.last)

    def report(self, day, weekly):
        days = days_for(day, weekly)
        first, last = midnight(days[0]), midnight(days[-1] + timedelta(days=1))
        records = self.db.execute(
            'SELECT id,begin,finish,app,title FROM periods WHERE finish>=? AND begin<? ORDER BY begin,id',
            (min(first, self.saved) if self.current else first, last))
        rows = []
        for rid, start, end, app, title in records:
            if self.current and rid == self.current[0]:
                end = self.last
            start, end = max(start, first), min(end, last)
            while start < end:
                local = date.fromtimestamp(start)
                boundary = midnight(local + timedelta(days=1))
                finish = min(end, boundary)
                rows.append(dict(id=f'{rid}-{local}', day=str(local), start=clock(start),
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
