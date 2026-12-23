"""Native model/view table and paint-only timeline."""
from functools import lru_cache
from journal import color
from reports import duration, groups
from qt import C, G, W, Qt, Signal

FA = C.QLocale('fa_IR')
JALALI = C.QCalendar(C.QCalendar.System.Jalali)
CENTER = Qt.AlignmentFlag.AlignCenter
ROLE = Qt.ItemDataRole


def persian_day(iso, pattern='d MMMM yyyy'):
    d = C.QDate.fromString(iso, Qt.DateFormat.ISODate)
    parts = JALALI.partsFromDate(d)
    month = JALALI.monthName(FA, parts.month, parts.year)
    weekday = FA.dayName(d.dayOfWeek())
    return (pattern.replace('dddd',weekday).replace('ddd',weekday)
            .replace('MMMM',month).replace('MMM',month)
            .replace('yyyy',str(parts.year)).replace('d',str(parts.day))
            .translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹')))


@lru_cache(maxsize=256)
def swatch(app):
    image = G.QPixmap(14, 14)
    image.fill(Qt.GlobalColor.transparent)
    p = G.QPainter(image)
    p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(G.QColor(color(app)))
    p.drawRoundedRect(1, 1, 12, 12, 3, 3)
    p.end()
    return G.QIcon(image)


class ActivityModel(C.QAbstractTableModel):
    english = False
    en_labels = dict(day="Date",start="Start",end="End",app="App",title="Window or tab",seconds="Duration",count="Intervals",share="Share")
    labels = dict(day='تاریخ', start='شروع', end='پایان', app='برنامه',
                  title='عنوان پنجره یا تب', seconds='مدت', count='تعداد بازه', share='سهم')

    def __init__(self, parent):
        super().__init__(parent)
        self.rows, self.cols = [], []
        self.order = None

    def update_rows(self, rows, weekly, mode):
        self.beginResetModel()
        if mode == 0:
            columns = (['day'] if weekly else []) + ['start','end','app','title','seconds']
            self.rows = list(rows)
        else:
            columns = ['app'] + (['title'] if mode == 1 else []) + ['count','share','seconds']
            self.rows = groups(rows, mode == 1)
            total = sum(r['seconds'] for r in rows)
            for r in self.rows:
                r['share'] = 100 * r['seconds'] / total if total else 0
        if self.cols != columns:
            self.order = None
        self.cols = columns
        self.apply_sort()
        self.endResetModel()

    def apply_sort(self):
        if self.order:
            key, reverse = self.order
            self.rows.sort(key=lambda row: row[key], reverse=reverse)

    def sort(self, column, order):
        if 0 <= column < len(self.cols):
            self.beginResetModel()
            self.order = self.cols[column], order == Qt.SortOrder.DescendingOrder
            self.apply_sort()
            self.endResetModel()

    def rowCount(self, parent=C.QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=C.QModelIndex()):
        return 0 if parent.isValid() else len(self.cols)

    def headerData(self, section, orientation, role=ROLE.DisplayRole):
        if role == ROLE.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return (self.en_labels if self.english else self.labels)[self.cols[section]]

    def data(self, index, role=ROLE.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        key = self.cols[index.column()]
        value = row[key]
        if role == ROLE.DisplayRole:
            if key == 'day':
                return value if self.english else persian_day(value)
            if key == 'seconds':
                return duration(value)
            if key == 'share':
                return f'{value:.1f}%'
            return str(value)
        if role == ROLE.ToolTipRole and key in ('app','title','day'):
            return str(value).replace('<','‹')
        if role == ROLE.TextAlignmentRole and key not in ('app','title'):
            return CENTER
        if key == 'app':
            if role == ROLE.DecorationRole:
                return swatch(value)
            if role == ROLE.BackgroundRole:
                tint = G.QColor(row['color'])
                tint.setAlpha(34)
                return tint


class ActivityChart(W.QWidget):
    picked = Signal(str)
    english = False
    ink = '#192d39'

    def __init__(self):
        super().__init__()
        self.rows, self.days, self.areas = [], [], []
        self.setMouseTracking(True)
        self.setMinimumWidth(430)
        self.setFixedHeight(108)

    def populate(self, rows, days):
        self.rows, self.days = rows, days
        self.setFixedHeight(122 if len(days) > 1 else 105)
        self.setCursor(Qt.CursorShape.PointingHandCursor if len(days)>1 else Qt.CursorShape.ArrowCursor)
        self.update()

    def mousePressEvent(self, event):
        if len(self.days)>1 and event.button() == Qt.MouseButton.LeftButton:
            i = min(len(self.days)-1,int(event.position().x()*len(self.days)/self.width()))
            self.picked.emit(self.days[i if self.english else -1-i])

    def mouseMoveEvent(self, event):
        for rect, text in reversed(self.areas):
            if rect.contains(event.position().toPoint()):
                W.QToolTip.showText(event.globalPosition().toPoint(), text.replace('<','‹'), self)
                return
        W.QToolTip.hideText()

    def paintEvent(self, event):
        self.areas.clear()
        p = G.QPainter(self)
        try:
            p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
            font = self.font()
            font.setPixelSize(13)
            p.setFont(font)
            p.setPen(G.QColor(self.ink))
            faded = G.QColor(self.ink)
            faded.setAlpha(22)
            if len(self.days)>1:
                self.week(p, faded)
            else:
                self.day(p, faded)
        finally:
            p.end()

    def day(self, p, faded):
        def pos(timestamp):
            h, m, s = map(int, timestamp.split(':'))
            return 20 + round((h*3600+m*60+s)*width/86400)
        width = self.width()-40
        p.fillRect(20, 15, width, 26, faded)
        for row in self.rows:
            x = pos(row['start'])
            rect = C.QRect(x, 15, max(1,pos(row['end'])-x), 26)
            p.fillRect(rect, G.QColor(row['color']))
            self.areas.append((rect, f"{row['app']} · {row['title']}\n{row['start']} – {row['end']}"))
        for i in range(0,25,3):
            p.drawText(C.QRect(round(i*width/24)-1,48,42,22), CENTER, f'{i:02}:00')
        x = self.width()-20
        apps = groups(self.rows)
        for i, app in enumerate(apps):
            label = f"{app['app']}   {duration(app['seconds'])}"
            length = p.fontMetrics().horizontalAdvance(label) + 28
            if x < length + 45:
                p.drawText(C.QRect(0,74,x,24), CENTER, f'+{len(apps)-i}')
                break
            p.fillRect(x-10,81,10,10,G.QColor(app['color']))
            p.drawText(C.QRect(x-length,74,length-14,24), CENTER,label)
            x -= length

    def week(self, p, faded):
        from collections import defaultdict
        by_day = defaultdict(list)
        for row in self.rows:
            by_day[row['day']].append(row)
        n = len(self.days)
        step = max(1,(n-1)//max(1,self.width()//6)+1)
        data = [groups([r for d in self.days[j:j+step] for r in by_day[d]]) for j in range(0,n,step)]
        gap = self.width()/len(data)
        totals = [sum(a['seconds'] for a in apps) for apps in data]
        scale = 66/max(1,max(totals))
        for i, apps in enumerate(data):
            x = round(gap*(i+.5 if self.english else len(data)-.5-i))
            w = max(3,min(75,int(gap*.67)))
            first = self.days[i*step]
            last = self.days[min(n-1,(i+1)*step-1)]
            dates = first if first==last else first+' – '+last
            self.areas.append((C.QRect(x-w//2,26,w,66),dates+'   '+duration(totals[i])))
            p.fillRect(x-w//2,26,w,66,faded)
            y = 92
            for app in apps:
                h = min(y-26,max(1,round(scale*app['seconds'])))
                y -= h
                rect = C.QRect(x-w//2,y,w,h)
                p.fillRect(rect,G.QColor(app['color']))
                self.areas.append((rect, dates+'  •  '+app['app']+'  '+duration(app['seconds'])))
            if gap>=76:
                p.drawText(C.QRect(x-40,0,80,23),CENTER,duration(totals[i]))
            every = max(1,int(84/gap)+1)
            if i%every==0 or gap>=76:
                date = C.QDate.fromString(first,Qt.DateFormat.ISODate)
                if n==7:
                    text = C.QLocale('en_US').dayName(date.dayOfWeek()) if self.english else persian_day(first,'dddd')
                else:
                    text = date.toString('MM/dd') if self.english else persian_day(first,'d MMM')
                p.drawText(C.QRect(min(self.width()-82,max(0,x-41)),95,82,23),CENTER,text)
