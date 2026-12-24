"""Local preferences, inclusive report dates and explicit history deletion."""
import json
import os
import sys
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from qt import C, G, W, Qt
from appearance import THEMES, effective, style, blend
from views import FA, JALALI
from shell import set_startup, startup_enabled, data_directory


def config_path():
    if sys.platform=='win32':
        return data_directory()/'settings.json'
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'rooznegar'/'settings.json'


@dataclass
class Options:
    language: str = 'fa'
    theme: str = 'auto'
    minimum: int = 1
    size: int = 15
    glass: bool = True
    compact: bool = False
    week_start: int = 5
    refresh: int = 2
    chart: bool = True

    def tr(self, fa, en):
        return fa if self.language == 'fa' else en

    @classmethod
    def load(cls):
        try:
            raw = json.loads(config_path().read_text(encoding='utf8'))
            result = cls()
            bounds = {'minimum':(1,86400),'size':(13,19),'week_start':(0,6),'refresh':(1,60)}
            for key, default in asdict(result).items():
                value = raw.get(key)
                if type(value) is not type(default):
                    continue
                if key in bounds and not bounds[key][0] <= value <= bounds[key][1]:
                    continue
                if key == 'language' and value not in ('fa','en'):
                    continue
                if key == 'theme' and value not in ('auto',*THEMES):
                    continue
                setattr(result,key,value)
            return result
        except (OSError,ValueError,AttributeError):
            return cls()

    def save(self):
        path = config_path()
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        target = C.QSaveFile(str(path))
        data = json.dumps(asdict(self),indent=2).encode()
        if (not target.open(C.QIODevice.OpenModeFlag.WriteOnly) or
                target.write(data)!=len(data) or not target.commit()):
            raise OSError(target.errorString())


def date_field(options, iso, with_time=False, last=False):
    control = W.QDateTimeEdit() if with_time else W.QDateEdit()
    control.setCalendarPopup(True)
    control.setLocale(options.tr(FA,C.QLocale('en_US')))
    if options.language=='fa':
        control.setCalendar(JALALI)
    control.setDateRange(C.QDate(1971,1,1), C.QDate(9998,12,31))
    control.setDate(C.QDate.fromString(iso,Qt.DateFormat.ISODate))
    control.setDisplayFormat('yyyy/MM/dd' + ('   HH:mm:ss' if with_time else ''))
    control.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    calendar = control.calendarWidget()
    calendar.setFirstDayOfWeek(Qt.DayOfWeek(options.week_start+1))
    calendar.setVerticalHeaderFormat(W.QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
    if with_time:
        control.setTime(C.QTime(23,59,59) if last else C.QTime(0,0,0))
    return control


def date_pair(parent):
    opt = parent.options
    tr = opt.tr
    dialog = W.QDialog(parent)
    dialog.setWindowTitle(tr('انتخاب بازه','Choose dates'))
    box = W.QVBoxLayout(dialog)
    box.setContentsMargins(22,20,22,20)
    box.setSpacing(14)
    form = W.QFormLayout()
    a = date_field(opt,parent.data['days'][0])
    b = date_field(opt,parent.data['days'][-1])
    form.addRow(tr('از تاریخ','From'),a)
    form.addRow(tr('تا تاریخ','Through'),b)
    box.addLayout(form)
    note = W.QLabel(tr('هر دو روز در گزارش محاسبه می‌شوند.','The report includes both dates.'))
    box.addWidget(note)
    actions = W.QHBoxLayout()
    box.addLayout(actions)
    apply = W.QPushButton(tr('نمایش گزارش','View report'))
    apply.setObjectName('apply')
    cancel = W.QPushButton(tr('انصراف','Cancel'))
    actions.addWidget(apply)
    actions.addWidget(cancel)
    def validate():
        ok = a.date() <= b.date()
        apply.setEnabled(ok)
        note.setText(tr('هر دو روز در گزارش محاسبه می‌شوند.','Both dates are included.') if ok
                     else tr('تاریخ پایان قبل از شروع است.','End date precedes start date.'))
    a.dateChanged.connect(validate)
    b.dateChanged.connect(validate)
    apply.clicked.connect(dialog.accept)
    cancel.clicked.connect(dialog.reject)
    if dialog.exec():
        return tuple(date.fromisoformat(x.date().toString(Qt.DateFormat.ISODate)) for x in (a,b))


class Tile(W.QPushButton):
    def __init__(self,name,theme,options):
        super().__init__(options.tr(theme.fa,theme.en))
        self.key = name
        self.theme = theme
        self.setObjectName('themeTile')
        self.setMinimumWidth(128)
        self.setFixedHeight(76)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(W.QSizePolicy.Policy.Expanding,W.QSizePolicy.Policy.Fixed)

    def paintEvent(self,event):
        t = self.theme
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(3,3,-3,-3)
        grad = G.QLinearGradient(0,0,self.width(),self.height())
        grad.setColorAt(0,G.QColor(blend(t.bg,t.secondary,25)))
        grad.setColorAt(1,G.QColor(t.card))
        p.setPen(G.QPen(G.QColor(t.accent if self.isChecked() or self.hasFocus()
                                   else blend(t.card,t.ink,24)),3 if self.isChecked() else 1))
        p.setBrush(grad)
        p.drawRoundedRect(rect,12,12)
        p.setPen(Qt.PenStyle.NoPen)
        for i,c in enumerate([t.ink,t.secondary,t.accent]):
            p.setBrush(G.QColor(c))
            p.drawEllipse(self.width()//2-23+i*16,14,15,15)
        p.setPen(G.QColor(t.ink))
        font = self.font()
        font.setBold(self.isChecked())
        font.setPixelSize(14)
        p.setFont(font)
        p.drawText(rect.adjusted(0,23,0,0),Qt.AlignmentFlag.AlignCenter,self.text())
        if self.isChecked():
            p.setBrush(G.QColor(t.accent))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(10,10,17,17)
            p.setPen(G.QPen(G.QColor(t.on),2))
            p.drawLine(14,18,17,21)
            p.drawLine(17,21,22,15)
        p.end()


class FontStep(W.QPushButton):
    """A scale-independent step button that doesn't use theme arrow glyphs."""
    def __init__(self, increase, title):
        super().__init__()
        self.increase = increase
        self.setObjectName('fontStep')
        self.setToolTip(title)
        self.setAccessibleName(title)
        self.setFixedSize(38, 36)
        self.setAutoDefault(False)
        self.setAutoRepeat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        p.setPen(G.QPen(self.palette().buttonText().color(), 2.2,
                        Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.translate(self.width() / 2, self.height() / 2)
        p.drawLine(-7, 0, 7, 0)
        if self.increase:
            p.drawLine(0, -7, 0, 7)
        p.end()


class Settings(W.QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        opt = window.options
        tr = self.tr_text = opt.tr
        self.setWindowTitle(tr('تنظیمات روزنگار','Rooznegar settings'))
        self.setLayoutDirection(window.layoutDirection())
        self.resize(804,626)
        self.layout_box = W.QVBoxLayout(self)
        self.layout_box.setContentsMargins(20,16,20,16)
        self.layout_box.setSpacing(14)
        self.pages = W.QTabWidget()
        self.layout_box.addWidget(self.pages)
        appearance = self.page(tr('ظاهر','Appearance'))
        head = W.QHBoxLayout()
        self.auto = W.QCheckBox(tr('هماهنگ با رنگ سیستم','Follow desktop colors'))
        self.auto.setChecked(opt.theme=='auto')
        head.addWidget(self.auto)
        head.addStretch()
        self.glass = W.QCheckBox(tr('پنل‌های شیشه‌ای','Glass panels'))
        self.glass.setChecked(opt.glass)
        head.addWidget(self.glass)
        appearance.addLayout(head)
        self.tiles = W.QButtonGroup(self)
        grid = W.QGridLayout()
        grid.setSpacing(7)
        appearance.addLayout(grid)
        for i,(key,theme) in enumerate(THEMES.items()):
            tile = Tile(key,theme,opt)
            tile.setChecked(theme is effective(opt.theme))
            grid.addWidget(tile,i//5,i%5)
            self.tiles.addButton(tile)
            tile.clicked.connect(self.pick)
        self.compact = W.QCheckBox(tr('ردیف‌های فشرده','Compact rows'))
        self.compact.setChecked(opt.compact)
        fonts = W.QHBoxLayout()
        fonts.setSpacing(14)
        font_label = W.QLabel(tr('اندازهٔ قلم وزیرمتن','Vazirmatn font size'))
        fonts.addWidget(font_label)
        fonts.addWidget(self.font_controls(opt))
        font_label.setBuddy(self.font_size)
        fonts.addStretch()
        fonts.addWidget(self.compact)
        appearance.addLayout(fonts)
        self.sample = W.QLabel(tr('روزنگار   •   پیش‌نمایش گزارش روزانه','Rooznegar   •   Daily activity preview'))
        self.sample.setAlignment(Qt.AlignmentFlag.AlignCenter)
        appearance.addWidget(self.sample)
        self.glass.toggled.connect(self.preview)
        self.font_size.valueChanged.connect(self.preview_size)
        self.auto.toggled.connect(self.preview)
        general = self.page(tr('زبان و ثبت فعالیت','Language & tracking'))
        form = W.QFormLayout()
        form.setVerticalSpacing(13)
        self.language = W.QComboBox()
        self.language.addItems(['فارسی','English'])
        self.language.setCurrentIndex(int(opt.language=='en'))
        form.addRow('زبان  /  Language',self.language)
        self.minimum = self.spin(1,86400,opt.minimum)
        form.addRow(tr('حداقل زمان هر بازه (ثانیه)','Minimum interval (seconds)'),self.minimum)
        self.explain = W.QLabel()
        self.explain.setWordWrap(True)
        self.explain.setObjectName('muted')
        self.minimum.valueChanged.connect(self.describe)
        self.describe()
        form.addRow(self.explain)
        self.first_day = W.QComboBox()
        self.first_day.addItems(tr(['دوشنبه','سه‌شنبه','چهارشنبه','پنج‌شنبه','جمعه','شنبه','یکشنبه'],
                              ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']))
        self.first_day.setCurrentIndex(opt.week_start)
        form.addRow(tr('آغاز هفته','Start of week'),self.first_day)
        self.refresh = self.spin(1,60,opt.refresh)
        form.addRow(tr('تازه‌سازی گزارش (ثانیه)','Report refresh (seconds)'),self.refresh)
        general.addLayout(form)
        self.show_chart = W.QCheckBox(tr('نمایش نمودار زمان','Show activity chart'))
        self.show_chart.setChecked(opt.chart)
        general.addWidget(self.show_chart)
        self.login = W.QCheckBox(tr('اجرای روزنگار هنگام ورود، با ثبت خاموش','Launch at login with recording off'))
        self.login.setChecked(startup_enabled())
        self.login.setEnabled(window.recorder is not None)
        general.addWidget(self.login)
        general.addStretch()
        self.history_page()
        actions = W.QHBoxLayout()
        actions.addStretch()
        self.cancel = W.QPushButton(tr('انصراف','Cancel'))
        self.cancel.clicked.connect(self.reject)
        self.save = W.QPushButton(tr('ذخیرهٔ تنظیمات','Save settings'))
        self.save.setObjectName('apply')
        self.save.clicked.connect(self.commit)
        actions.addWidget(self.cancel)
        actions.addWidget(self.save)
        self.layout_box.addLayout(actions)
        self.preview()

    def page(self,title):
        widget = W.QWidget()
        self.pages.addTab(widget,title)
        box = W.QVBoxLayout(widget)
        box.setContentsMargins(18,18,18,18)
        box.setSpacing(14)
        return box

    def font_controls(self, opt):
        tr = opt.tr
        frame = W.QFrame()
        frame.setObjectName('fontControls')
        frame.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        layout = W.QHBoxLayout(frame)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        self.smaller = FontStep(False, tr('کوچک‌تر کردن قلم', 'Decrease font size'))
        self.larger = FontStep(True, tr('بزرگ‌تر کردن قلم', 'Increase font size'))
        box = self.font_size = W.QSpinBox()
        box.setObjectName('fontSize')
        box.setAccessibleName(tr('اندازهٔ قلم به پیکسل', 'Font size in pixels'))
        box.setLocale(tr(FA, C.QLocale('en_US')))
        box.setRange(13, 19)
        box.setButtonSymbols(W.QAbstractSpinBox.ButtonSymbols.NoButtons)
        box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.setFixedSize(58, 36)
        box.setValue(opt.size)
        self.smaller.clicked.connect(box.stepDown)
        self.larger.clicked.connect(box.stepUp)
        for control in (self.smaller, box, self.larger):
            layout.addWidget(control)
        return frame

    def spin(self,a,b,value):
        box = W.QSpinBox()
        box.setRange(a,b)
        box.setValue(value)
        box.setMinimumWidth(115)
        return box

    def describe(self):
        n = self.minimum.value()
        self.explain.setText(self.tr_text(
            f'از بازهٔ بعدی، حضور پیوستهٔ کمتر از {n} ثانیه ذخیره نمی‌شود. پس از رسیدن به این حد، زمان از ابتدا حساب می‌شود. سوابق قبلی تغییری نمی‌کنند.',
            f'Starting with the next interval, visits under {n} seconds are discarded. Qualifying visits count from their start. Existing history stays intact.'))

    def pick(self):
        self.auto.setChecked(False)
        self.preview()

    def preview(self):
        name = 'auto' if self.auto.isChecked() else self.tiles.checkedButton().key
        theme = effective(name)
        self.setStyleSheet(style(theme,self.glass.isChecked(),15))
        self.preview_theme = theme
        self.preview_size()

    def preview_size(self):
        theme = self.preview_theme
        size = self.font_size.value()
        self.smaller.setEnabled(size > self.font_size.minimum())
        self.larger.setEnabled(size < self.font_size.maximum())
        self.sample.setStyleSheet(f'font-size:{size}px;color:{theme.accent};background:{theme.bg};border-radius:10px;padding:8px')

    def commit(self):
        opt = Options(language=['fa','en'][self.language.currentIndex()],
                      theme='auto' if self.auto.isChecked() else self.tiles.checkedButton().key,
                      minimum=self.minimum.value(),size=self.font_size.value(),glass=self.glass.isChecked(),
                      compact=self.compact.isChecked(),week_start=self.first_day.currentIndex(),
                      refresh=self.refresh.value(),chart=self.show_chart.isChecked())
        try:
            if self.window.recorder:
                if self.login.isChecked() != startup_enabled():
                    set_startup(self.login.isChecked())
                opt.save()
        except OSError as error:
            W.QMessageBox.warning(self,self.windowTitle(),str(error))
            return
        self.window.apply_options(opt)
        self.accept()

    def history_page(self):
        tr = self.tr_text
        box = self.page(tr('مدیریت داده‌ها','Manage data'))
        self.path_label = W.QLabel(str(self.window.journal.path))
        self.path_label.setTextFormat(Qt.TextFormat.PlainText)
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setWordWrap(True)
        self.path_label.setObjectName('muted')
        box.addWidget(self.path_label)
        info = W.QLabel(tr('حذف دائمی برای همهٔ برنامه‌ها انجام می‌شود. فیلترهای گزارش اثری ندارند. فقط بخش داخل محدوده، شامل ثانیهٔ پایان، پاک می‌شود.',
                           'Permanent deletion covers all apps, regardless of report filters. Only time inside the range is removed, including the last second.'))
        info.setWordWrap(True)
        box.addWidget(info)
        form = W.QFormLayout()
        days = self.window.data['days']
        self.start = date_field(self.window.options,days[0],True)
        self.end = date_field(self.window.options,days[-1],True,True)
        form.addRow(tr('شروع','From'),self.start)
        form.addRow(tr('پایان','Through'),self.end)
        box.addLayout(form)
        self.remove = W.QPushButton(tr('حذف دائمی محدوده','Permanently delete range'))
        self.wipe = W.QPushButton(tr('حذف کامل پایگاه داده','Delete entire database'))
        for btn in (self.remove,self.wipe):
            btn.setObjectName('danger')
            btn.setAutoDefault(False)
        self.remove.clicked.connect(lambda: self.delete(False))
        self.wipe.clicked.connect(lambda: self.delete(True))
        box.addWidget(self.remove)
        box.addSpacing(10)
        note = W.QLabel(tr('حذف کل پایگاه داده تمام تاریخچه را پاک می‌کند. تنظیمات و فایل‌های اکسل باقی می‌مانند.',
                           'Deleting the database removes all history. Settings and exported workbooks are kept.'))
        note.setWordWrap(True)
        box.addWidget(note)
        box.addWidget(self.wipe)
        self.feedback = W.QLabel()
        self.feedback.setWordWrap(True)
        box.addWidget(self.feedback)
        box.addStretch()
        if self.busy():
            self.feedback.setText(tr('برای حذف، ابتدا ثبت فعالیت را خاموش کنید.','Stop recording before deleting data.'))

    def busy(self):
        rec = self.window.recorder
        return bool((rec and rec.recording) or self.window.journal.pending)

    def delete(self, everything):
        tr = self.tr_text
        journal = self.window.journal
        if self.busy():
            self.feedback.setText(tr('ابتدا ثبت را خاموش کنید.','Stop recording first.'))
            return
        start = self.start.dateTime().toSecsSinceEpoch()
        end = self.end.dateTime().toSecsSinceEpoch()+1
        if not everything and start >= end:
            self.feedback.setText(tr('محدودهٔ زمانی نامعتبر است.','Invalid time range.'))
            return
        count = journal.affected() if everything else journal.affected(start,end)
        if not count and not everything:
            self.feedback.setText(tr('بازه‌ای در این محدوده نیست.','No matching history.'))
            return
        title = self.wipe.text() if everything else self.remove.text()
        if everything:
            word = tr('حذف','DELETE')
            answer,ok = W.QInputDialog.getText(self,title,tr(
                f'تمام {count} رکورد برای همیشه حذف می‌شوند. برای تأیید «حذف» را بنویسید.',
                f'All {count} records will be permanently removed. Type DELETE to confirm.'))
            if not ok or answer.strip()!=word:
                return
        else:
            text = self.start.text()+'  →  '+self.end.text()+'\n'+tr(
                f'این کار روی {count} رکورد اثر دارد و برگشت‌پذیر نیست. ادامه می‌دهید؟',
                f'This affects {count} records and cannot be undone. Continue?')
            choice = W.QMessageBox.warning(self,title,text,W.QMessageBox.StandardButton.Yes |
                                            W.QMessageBox.StandardButton.Cancel,W.QMessageBox.StandardButton.Cancel)
            if choice != W.QMessageBox.StandardButton.Yes:
                return
        if self.busy():
            self.feedback.setText(tr('ثبت فعال شده است. حذف انجام نشد.','Recording started. Deletion cancelled.'))
            return
        try:
            if everything:
                journal.erase_database()
            else:
                journal.erase(start,end)
        except Exception as err:
            W.QMessageBox.critical(self,title,str(err))
            return
        self.window.reload(force=True)
        self.feedback.setText(tr('حذف دائمی انجام شد.','Permanently deleted.'))
