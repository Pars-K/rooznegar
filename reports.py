"""Selection rules shared by the table, chart, totals and Excel export."""
from collections import defaultdict


def duration(seconds):
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f'{hours:02}:{minutes:02}:{seconds:02}'


def groups(rows, titles=False):
    result = {}
    for row in rows:
        key = (row['app'], row['title']) if titles else row['app']
        group = result.setdefault(key, dict(row, count=0, seconds=0))
        group['seconds'] += row['seconds']
        group['count'] += 1
    return sorted(result.values(), key=lambda r: -r['seconds'])


class Selection:
    def __init__(self):
        self.default = True
        self.apps = {}
        self.entries = {}

    def included(self, app, title):
        return self.entries.get((app, title), self.apps.get(app, self.default))

    def set_app(self, app, checked):
        self.apps[app] = checked
        self.entries = {k: v for k, v in self.entries.items() if k[0] != app}

    def filter(self, rows, text):
        text = text.casefold().strip()
        totals = defaultdict(lambda: defaultdict(int))
        visible = []
        for row in rows:
            app, title = row['app'], row['title']
            if text and text not in (app + ' ' + title).casefold():
                continue
            totals[app][title] += row['seconds']
            if self.included(app, title):
                visible.append(row)
        return totals, visible
