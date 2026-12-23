"""Rooznegar's native, right-to-left report window."""
from datetime import date, timedelta
from pathlib import Path
from qt import C, G, W, Qt
from views import ActivityChart, ActivityModel, persian_day, swatch, FA, JALALI
from reports import Selection, duration
from shell import Tray
from exporter import workbook

CHECK = Qt.CheckState
SIZE = W.QHeaderView.ResizeMode


def label(text='', name=''):
    widget = W.QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, callback=None, name=''):
    widget = W.QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if callback:
        widget.clicked.connect(lambda: callback())
    return widget


def row(parent, spacing=10):
    box = W.QHBoxLayout()
    box.setSpacing(spacing)
    parent.addLayout(box)
    return box


def panel(layout, horizontal=False, stretch=0):
    frame = W.QFrame()
    frame.setObjectName('panel')
    layout.addWidget(frame, stretch)
    box = (W.QHBoxLayout if horizontal else W.QVBoxLayout)(frame)
    box.setContentsMargins(16,12,16,12)
    box.setSpacing(10)
    return box


class Window(W.QMainWindow):
    def __init__(self, journal, recorder):
        super().__init__()
        self.journal, self.recorder = journal, recorder
        self.day = self.today = date.today()
        self.weekly = False
        self.selection = Selection()
        self.previous = None
        self.data = {'days': [], 'rows': []}
        self.visible_rows = []
        self.setWindowTitle('روزنگار  |  Rooznegar')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(1220,785)
        self.setMinimumSize(945,610)
        root = W.QWidget()
        self.setCentralWidget(root)
        body = W.QVBoxLayout(root)
        body.setContentsMargins(22,16,22,14)
        body.setSpacing(12)
        top = row(body)
        self.logo = label()
        top.addWidget(self.logo)
        top.addWidget(label('روزنگار','brand'))
        top.addStretch()
        self.state = label('', 'muted')
        top.addWidget(self.state)
        self.record = button('روشن کردن ثبت', self.toggle, 'record')
        self.record.setEnabled(recorder is not None)
        top.addWidget(self.record)
        self.tray = Tray(self, recorder is None)
        self.menu_button = button('تنظیمات')
        self.menu_button.setMenu(self.tray.menu)
        top.addWidget(self.menu_button)
        self.notice = label('', 'notice')
        self.notice.setWordWrap(True)
        self.notice.hide()
        body.addWidget(self.notice)

        nav = row(body, 7)
        self.daily = button('روزانه', lambda: self.navigate(self.day, False))
        self.week = button('هفتگی', lambda: self.navigate(self.day, True))
        for btn in (self.daily, self.week):
            btn.setCheckable(True)
            nav.addWidget(btn)
        nav.addSpacing(15)
        nav.addWidget(button('›', lambda: self.move_period(-1)))
        self.date_btn = button('', self.calendar)
        nav.addWidget(self.date_btn)
        nav.addWidget(button('‹', lambda: self.move_period(1)))
        nav.addWidget(button('امروز',lambda: self.navigate(date.today())))
        nav.addStretch()
        self.save = button('↓   خروجی اکسل', self.export, 'export')
        nav.addWidget(self.save)

        summary = panel(body, True)
        metrics = W.QVBoxLayout()
        metrics.setSpacing(2)
        self.caption = label('مجموع زمان ثبت‌شده','muted')
        metrics.addWidget(self.caption)
        self.total = label('', 'total')
        self.total.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.total.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.total.setMinimumWidth(210)
        metrics.addWidget(self.total)
        self.counts = label('', 'muted')
        metrics.addWidget(self.counts)
        summary.addLayout(metrics)
        self.chart = ActivityChart()
        self.chart.picked.connect(lambda s: self.navigate(date.fromisoformat(s),False))
        summary.addWidget(self.chart, 1)

        content = row(body,14)
        body.setStretchFactor(content,1)
        sidebar = panel(content,stretch=1)
        sidebar.parentWidget().setMinimumWidth(265)
        sidebar.parentWidget().setMaximumWidth(337)
        controls = row(sidebar)
        controls.addWidget(label('فیلتر فعالیت‌ها','section'))
        controls.addStretch()
        controls.addWidget(button('بازنشانی',self.reset,'reset'))
        self.query = W.QLineEdit()
        self.query.setPlaceholderText('جست‌وجوی برنامه یا عنوان…')
        self.query.setClearButtonEnabled(True)
        self.query.textChanged.connect(self.refresh_filters)
        sidebar.addWidget(self.query)
        self.all = W.QCheckBox('انتخاب همه')
        self.all.clicked.connect(self.check_all)
        sidebar.addWidget(self.all)
        self.tree = W.QTreeWidget()
        self.tree_shape = None
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(2)
        self.tree.setIndentation(15)
        self.tree.setUniformRowHeights(True)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,SIZE.Stretch)
        self.tree.header().setSectionResizeMode(1,SIZE.ResizeToContents)
        self.tree.itemChanged.connect(self.item_checked)
        sidebar.addWidget(self.tree,1)

        sheet = panel(content,stretch=3)
        self.tabs = W.QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        for title in ['بازه‌های زمانی','جمع هر عنوان','جمع هر برنامه']:
            self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self.render)
        sheet.addWidget(self.tabs)
        self.table = W.QTableView()
        self.model = ActivityModel(self.table)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(40)
        header = self.table.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(False)
        header.sectionClicked.connect(self.sort)
        sheet.addWidget(self.table,1)
        self.empty = label('', 'muted')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        sheet.addWidget(self.empty,1)
        self.hint = label('', 'muted')
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.hint)
        self.theme()
        self.sync()
        self.reload()
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1500)

    def theme(self):
        dark = W.QApplication.palette().window().color().lightness() < 130
        self.dark = dark
        bg, base, soft, border, ink, muted, accent = (
            ('#171e26','#212b35','#293642','#394752','#ecf4f7','#bacad4','#6edfc2')
            if dark else
            ('#f2f6f8','#ffffff','#f6f9fb','#d9e3e8','#173445','#566e7e','#067461'))
        self.setStyleSheet(f"""
            QMainWindow {{background:{bg}}}
            QWidget {{color:{ink}; font-size:14px}}
            QFrame#panel {{background:{base};border:1px solid {border};border-radius:15px}}
            QLabel#brand {{font-weight:bold;font-size:25px}}
            QLabel#section {{font-weight:bold;font-size:16px}}
            QLabel#total {{font-weight:bold;font-size:37px}}
            QLabel#muted {{color:{muted};font-size:13px}}
            QLabel#notice {{background:#ffecd0;color:#763708;padding:8px;border-radius:7px}}
            QPushButton,QLineEdit {{background:{base}; border:1px solid {border};border-radius:8px;
                                    padding:7px 12px;min-height:20px}}
            QPushButton:hover,QLineEdit:focus {{border:1px solid {accent}}}
            QPushButton:checked,QPushButton#record {{background:#087968;color:white;border-color:#087968}}
            QPushButton#record[active="true"] {{background:#b43550;border-color:#b43550}}
            QPushButton#reset {{border:none;padding:4px;font-size:12px;color:{accent}}}
            QPushButton#export {{color:{accent};border-color:{accent};font-weight:bold}}
            QPushButton:disabled,QPushButton#export:disabled {{color:{muted};background:{soft};border-color:{border}}}
            QTreeWidget,QTableView {{background:{base};alternate-background-color:{soft};border:0;
                                      selection-background-color:#127968;selection-color:white}}
            QTreeWidget::item {{height:32px}}
            QTreeWidget::item:selected {{background:{soft};color:{ink}}}
            QTreeWidget {{font-size:13px}}
            QHeaderView::section {{background:{soft};border:0;padding:8px;color:{muted}}}
            QTabBar::tab {{background:transparent;padding:9px 14px;color:{muted};border-bottom:3px solid transparent}}
            QTabBar::tab:selected {{color:{accent};border-color:{accent};font-weight:bold}}
            QMenu {{background:{base};border:1px solid {border};padding:6px}}
            QMenu::item {{padding:8px 24px}}
            QMenu::item:selected {{background:{soft}}}
        """)

    def tick(self):
        self.sync()
        if (W.QApplication.palette().window().color().lightness() < 130) != self.dark:
            self.theme()
        if not self.isVisible() or self.isMinimized():
            return
        if date.today() != self.today:
            if self.day == self.today:
                self.day = date.today()
            self.today = date.today()
            self.reload()
        elif self.recorder and self.recorder.recording:
            self.reload()

    def sync(self):
        active = bool(self.recorder and self.recorder.recording)
        error = self.recorder.error if self.recorder else ''
        available = self.tray.available()
        if (active,error,available) == self.previous:
            return
        self.previous = active,error,available
        self.tray.status(active)
        self.logo.setPixmap(self.tray.icons[1].pixmap(38,38))
        self.state.setText(('●  در حال ثبت' if active else 'ثبت خاموش است') if self.recorder else 'نسخهٔ نمایشی')
        self.record.setText('خاموش کردن ثبت' if active else 'روشن کردن ثبت')
        self.record.setProperty('active',active)
        self.record.style().unpolish(self.record)
        self.record.style().polish(self.record)
        self.notice.setText(error)
        self.notice.setVisible(bool(error))
        if error and not self.isVisible():
            self.reveal()
        self.hint.setText(('بستن پنجره، ثبت را متوقف نمی‌کند.   •   کلیک روی آیکون کنار ساعت برای روشن و خاموش کردن ثبت'
                           if available else 'آیکون کنار ساعت در دسترس نیست. با بستن پنجره برنامه متوقف می‌شود.')
                          if self.recorder else 'داده‌های نمایشی  •  هیچ فعالیتی ثبت نمی‌شود.')

    def toggle(self):
        if self.recorder:
            if self.recorder.recording:
                self.recorder.stop()
            else:
                self.recorder.start()
            self.sync()
            if self.isVisible():
                self.reload()

    def reveal(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        self.tick()
        self.reload()

    def closeEvent(self,event):
        if self.tray.available():
            event.ignore()
            self.hide()
        else:
            event.accept()
            W.QApplication.quit()

    def calendar(self):
        dialog = W.QDialog(self)
        dialog.setWindowTitle('انتخاب روز')
        calendar = W.QCalendarWidget()
        calendar.setLocale(FA)
        calendar.setCalendar(JALALI)
        calendar.setFirstDayOfWeek(Qt.DayOfWeek.Saturday)
        calendar.setVerticalHeaderFormat(W.QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        calendar.setDateRange(C.QDate(1971,1,1), C.QDate(9998,12,31))
        calendar.setSelectedDate(C.QDate(self.day.year,self.day.month,self.day.day))
        W.QVBoxLayout(dialog).addWidget(calendar)
        calendar.clicked.connect(lambda d: dialog.accept())
        calendar.activated.connect(lambda d: dialog.accept())
        if dialog.exec():
            d = calendar.selectedDate()
            self.navigate(date(d.year(), d.month(), d.day()))

    def move_period(self, direction):
        self.navigate(self.day + timedelta(days=(7 if self.weekly else 1)*direction))

    def navigate(self, day, weekly=None):
        if 1971 <= day.year <= 9998:
            self.day = day
        if weekly is not None:
            self.weekly = weekly
        self.selection = Selection()
        with C.QSignalBlocker(self.query):
            self.query.clear()
        self.reload(force=True)

    def reload(self, force=False):
        report = self.journal.report(self.day, self.weekly)
        if not force and self.data == report:
            return
        self.data = report
        days = report['days']
        self.daily.setChecked(not self.weekly)
        self.week.setChecked(self.weekly)
        self.date_btn.setText(persian_day(days[0],'d MMMM') + ' تا ' + persian_day(days[-1])
                              if self.weekly else persian_day(days[0],'dddd، d MMMM yyyy'))
        self.refresh_filters()

    def reset(self):
        self.selection = Selection()
        self.query.clear()
        self.refresh_filters()

    def check_all(self, checked):
        if self.query.text().strip():
            for app, titles in self.matches.items():
                for title in titles:
                    self.selection.entries[app,title] = checked
        else:
            self.selection = Selection()
            self.selection.default = checked
        self.refresh_filters()

    def item_checked(self, item, column):
        app, title = item.data(0,Qt.ItemDataRole.UserRole)
        checked = item.checkState(0) == CHECK.Checked
        if title is not None:
            self.selection.entries[app,title] = checked
        elif self.query.text().strip():
            for t in self.matches[app]:
                self.selection.entries[app,t] = checked
        else:
            self.selection.set_app(app,checked)
        self.refresh_filters()

    def refresh_filters(self):
        self.matches, self.visible_rows = self.selection.filter(self.data['rows'],self.query.text())
        tree = self.tree
        scroll = tree.verticalScrollBar().value()
        collapsed = {tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())
                     if not tree.topLevelItem(i).isExpanded()}
        count = chosen = 0
        # Keep items alive during itemChanged and periodic duration updates.
        shape = {app: frozenset(titles) for app,titles in self.matches.items()}
        rebuild = shape != self.tree_shape
        self.tree_shape = shape
        with C.QSignalBlocker(tree):
            if rebuild:
                tree.clear()
                self.nodes = {}
            for app, titles in sorted(self.matches.items(),key=lambda it:-sum(it[1].values())):
                if rebuild:
                    parent = W.QTreeWidgetItem(tree,[app])
                    parent.setIcon(0,swatch(app))
                    parent.setData(0,Qt.ItemDataRole.UserRole,(app,None))
                    parent.setToolTip(0,app.replace('<','‹'))
                    self.nodes[app,None] = parent
                parent = self.nodes[app,None]
                parent.setText(1,duration(sum(titles.values())))
                selected = 0
                for title,seconds in sorted(titles.items(),key=lambda it:-it[1]):
                    if rebuild:
                        child = W.QTreeWidgetItem(parent,[title])
                        child.setData(0,Qt.ItemDataRole.UserRole,(app,title))
                        child.setToolTip(0,title.replace('<','‹'))
                        self.nodes[app,title] = child
                    child = self.nodes[app,title]
                    child.setText(1,duration(seconds))
                    include = self.selection.included(app,title)
                    child.setCheckState(0, CHECK.Checked if include else CHECK.Unchecked)
                    selected += include
                count += len(titles)
                chosen += selected
                parent.setCheckState(0, CHECK.Checked if selected==len(titles) else
                                     CHECK.PartiallyChecked if selected else CHECK.Unchecked)
                parent.setExpanded(app not in collapsed)
            tree.verticalScrollBar().setValue(scroll)
        self.all.setEnabled(bool(count))
        self.all.setTristate(False)
        self.all.setChecked(bool(chosen) and chosen==count)
        self.all.setText(f'انتخاب همه   ({chosen} از {count} عنوان)')
        self.render()

    def sort(self, column):
        header = self.table.horizontalHeader()
        descending = (self.model.order or (None,True)) == (self.model.cols[column], False)
        order = Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder
        self.model.sort(column,order)
        header.setSortIndicator(column,order)
        header.setSortIndicatorShown(True)

    def render(self):
        rows = self.visible_rows
        days = self.data['days']
        apps = len({r['app'] for r in rows})
        titles = len({(r['app'],r['title']) for r in rows})
        self.caption.setText('مجموع زمان ثبت‌شده' if len(rows)==len(self.data['rows']) else 'مجموع زمان انتخاب‌شده')
        self.total.setText(duration(sum(r['seconds'] for r in rows)))
        self.counts.setText(f'{apps} برنامه   •   {titles} عنوان   •   {len(rows)} بازه')
        self.chart.populate(rows,days)
        self.save.setEnabled(bool(rows))
        self.empty.setVisible(not rows)
        self.empty.setText('نتیجه‌ای پیدا نشد. فیلترها را بازنشانی کنید.' if self.data['rows']
                           else 'برای این تاریخ هنوز بازه‌ای ثبت نشده است.')
        self.table.setVisible(bool(rows))
        scroll = self.table.verticalScrollBar().value()
        old = self.model.cols
        self.model.update_rows(rows,self.weekly,self.tabs.currentIndex())
        if old != self.model.cols:
            header = self.table.horizontalHeader()
            header.setSortIndicatorShown(False)
            for idx,key in enumerate(self.model.cols):
                stretch = key == ('title' if 'title' in self.model.cols else 'app')
                header.setSectionResizeMode(idx,SIZE.Stretch if stretch else SIZE.Interactive)
                if not stretch:
                    self.table.setColumnWidth(idx,{'app':144,'day':122,'count':112}.get(key,96))
            header.setMinimumSectionSize(86)
        self.table.verticalScrollBar().setValue(scroll)

    def export(self):
        rows = list(self.model.rows if self.tabs.currentIndex()==0 else self.visible_rows)
        days = self.data['days']
        name = 'Rooznegar-'+days[0]+('-week' if self.weekly else '')+'.xlsx'
        folder = C.QStandardPaths.writableLocation(C.QStandardPaths.StandardLocation.DocumentsLocation)
        path,_ = W.QFileDialog.getSaveFileName(self,'ذخیرهٔ گزارش',str(Path(folder)/name),'Excel (*.xlsx)')
        if not path:
            return
        if not path.lower().endswith('.xlsx'):
            path += '.xlsx'
            if Path(path).exists() and W.QMessageBox.question(self,'روزنگار','فایل قبلی جایگزین شود؟') != W.QMessageBox.StandardButton.Yes:
                return
        try:
            output = C.QSaveFile(path)
            data = workbook(rows,days)
            if (not output.open(C.QIODevice.OpenModeFlag.WriteOnly) or
                    output.write(data) != len(data) or not output.commit()):
                raise OSError(output.errorString())
            self.statusBar().showMessage('ذخیره شد  •  '+path,6000)
        except Exception as error:
            W.QMessageBox.warning(self,'خطا در ذخیرهٔ گزارش',str(error))
