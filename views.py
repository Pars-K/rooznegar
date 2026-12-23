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
            return self.labels[self.cols[section]]

    def data(self, index, role=ROLE.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        key = self.cols[index.column()]
        value = row[key]
        if role == ROLE.DisplayRole:
            if key == 'day':
                return persian_day(value, 'ddd d MMM')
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
        if len(self.days) == 7 and event.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(self.days[6 - min(6, int(event.position().x()*7/self.width()))])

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
            font.setPixelSize(12)
            p.setFont(font)
            p.setPen(self.palette().color(G.QPalette.ColorRole.Text))
            faded = self.palette().color(G.QPalette.ColorRole.Text)
            faded.setAlpha(22)
            if len(self.days) == 7:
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
        data = [groups([r for r in self.rows if r['day']==d]) for d in self.days]
        totals = [sum(a['seconds'] for a in apps) for apps in data]
        scale = 66/max(1,max(totals))
        for i, apps in enumerate(data):
            x = round(self.width()*(6.5-i)/7)
            w = int(self.width()/13)
            p.fillRect(x-w//2,26,w,66,faded)
            y = 92
            for app in apps:
                h = min(y-26,max(1,round(scale*app['seconds'])))
                y -= h
                rect = C.QRect(x-w//2,y,w,h)
                p.fillRect(rect,G.QColor(app['color']))
                self.areas.append((rect, app['app']+'  '+duration(app['seconds'])))
            p.drawText(C.QRect(x-43,0,86,23),CENTER,duration(totals[i]))
            p.drawText(C.QRect(x-43,95,86,23),CENTER,persian_day(self.days[i],'dddd'))
