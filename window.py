"""Rooznegar's native, right-to-left report window."""
from datetime import date, timedelta
from pathlib import Path
from qt import C, G, W, Qt
from views import ActivityChart, ActivityModel, persian_day, swatch, FA, JALALI
from reports import Selection, duration
from shell import Tray
from exporter import workbook
from appearance import Backdrop, load_fonts, effective, style, THEMES
from preferences import Options, Settings, date_pair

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
        load_fonts()
        self.options = Options.load() if recorder else Options()
        self.through = None
        self.day = self.today = date.today()
        self.weekly = False
        self.selection = Selection()
        self.previous = None
        self.data = {'days': [], 'rows': []}
        self.visible_rows = []
        self.setWindowTitle('روزنگار  |  Rooznegar')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(1290,830)
        self.setMinimumSize(945,610)
        root = Backdrop()
        self.setCentralWidget(root)
        body = W.QVBoxLayout(root)
        body.setContentsMargins(22,16,22,14)
        body.setSpacing(12)
        top = row(body)
        self.logo = label()
        top.addWidget(self.logo)
        self.brand = label('روزنگار','brand')
        top.addWidget(self.brand)
        top.addStretch()
        self.state = label('', 'muted')
        top.addWidget(self.state)
        self.record = button('روشن کردن ثبت', self.toggle, 'record')
        self.record.setEnabled(recorder is not None)
        top.addWidget(self.record)
        self.tray = Tray(self, recorder is None)
        self.menu_button = button('تنظیمات')
        self.menu_button.clicked.connect(self.settings)
        top.addWidget(self.menu_button)
        self.notice = label('', 'notice')
        self.notice.setWordWrap(True)
        self.notice.hide()
        body.addWidget(self.notice)

        nav = row(body, 7)
        self.daily = button('روزانه', lambda: self.navigate(self.day, False))
        self.week = button('هفتگی', lambda: self.navigate(self.day, True))
        self.range_button = button('',self.pick_range)
        self.range_button.setMinimumWidth(124)
        for btn in (self.daily, self.week,self.range_button):
            btn.setCheckable(True)
            nav.addWidget(btn)
        nav.addSpacing(15)
        self.prev = button('›',lambda: self.move_period(-1))
        nav.addWidget(self.prev)
        self.date_btn = button('', self.calendar)
        nav.addWidget(self.date_btn)
        self.next = button('‹',lambda: self.move_period(1))
        nav.addWidget(self.next)
        self.today_button = button('امروز',lambda: self.navigate(date.today()))
        nav.addWidget(self.today_button)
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
        sidebar.parentWidget().setMinimumWidth(305)
        sidebar.parentWidget().setMaximumWidth(337)
        controls = row(sidebar)
        self.filters = label('فیلتر فعالیت‌ها','section')
        controls.addWidget(self.filters)
        controls.addStretch()
        self.reset_button = button('بازنشانی',self.reset,'reset')
        controls.addWidget(self.reset_button)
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
        table_tools = row(sheet)
        table_tools.addWidget(self.tabs,1)
        self.delete_button = button('',self.delete_selected,'deleteRow')
        table_tools.addWidget(self.delete_button)
        self.table = W.QTableView()
        self.model = ActivityModel(self.table)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.selectionModel().selectionChanged.connect(self.update_delete)
        self.delete_key = G.QShortcut(G.QKeySequence(Qt.Key.Key_Delete), self.table)
        self.delete_key.setContext(Qt.ShortcutContext.WidgetShortcut)
        self.delete_key.activated.connect(self.delete_selected)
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
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.apply_options(self.options)

    def settings(self):
        Settings(self).exec()

    def pick_range(self):
        result = date_pair(self)
        if result:
            self.navigate(result[0],False,result[1])
        else:
            self.range_button.setChecked(self.through is not None)

    def apply_options(self,opt):
        self.options = opt
        self.journal.minimum = opt.minimum
        tr = opt.tr
        self.tr_text = tr
        direction = tr(Qt.LayoutDirection.RightToLeft,Qt.LayoutDirection.LeftToRight)
        W.QApplication.setLayoutDirection(direction)
        self.setLayoutDirection(direction)
        self.setWindowTitle(tr('روزنگار  |  Rooznegar','Rooznegar'))
        self.brand.setText(tr('روزنگار','Rooznegar'))
        self.menu_button.setText(tr('تنظیمات','Settings'))
        self.daily.setText(tr('روزانه','Day'))
        self.week.setText(tr('هفتگی','Week'))
        self.range_button.setText(tr('بازهٔ دلخواه','Date range'))
        self.prev.setText('‹')
        self.next.setText('›')
        self.prev.setToolTip(tr('بازهٔ قبل','Previous period'))
        self.next.setToolTip(tr('بازهٔ بعد','Next period'))
        self.today_button.setText(tr('امروز','Today'))
        self.save.setText(tr('↓   خروجی اکسل','↓   Export Excel'))
        self.delete_button.setText(tr('حذف سطر','Delete row'))
        self.filters.setText(tr('فیلتر فعالیت‌ها','Filter activity'))
        self.reset_button.setText(tr('بازنشانی','Reset'))
        self.query.setPlaceholderText(tr('جست‌وجوی برنامه یا عنوان…','Search apps or titles…'))
        self.total.setAlignment(tr(Qt.AlignmentFlag.AlignRight,Qt.AlignmentFlag.AlignLeft) |
                                Qt.AlignmentFlag.AlignVCenter)
        self.model.english = self.chart.english = opt.language == 'en'
        self.chart.setVisible(opt.chart)
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal,0,max(0,len(self.model.cols)-1))
        for i,title in enumerate(tr(['بازه‌های زمانی','جمع هر عنوان','جمع هر برنامه'],
                                     ['Intervals','By title','By app'])):
            self.tabs.setTabText(i,title)
        self.table.verticalHeader().setDefaultSectionSize(opt.size+(20 if opt.compact else 30))
        self.timer.start(opt.refresh*1000)
        self.previous = None
        self.theme()
        self.sync()
        self.reload(force=True)

    def theme(self):
        opt = self.options
        theme = effective(opt.theme)
        self.current_theme = theme
        root = self.centralWidget()
        root.theme = theme
        root.glass = opt.glass and theme is not THEMES['contrast']
        root.update()
        self.setStyleSheet(style(theme,root.glass,opt.size,opt.compact))
        for control in (self.range_button, self.week, self.daily, self.save, self.record, self.menu_button):
            control.setMinimumWidth(control.fontMetrics().horizontalAdvance(control.text()) + 44)
        self.chart.ink = theme.ink
        self.chart.update()

    def tick(self):
        self.sync()
        if effective(self.options.theme) is not self.current_theme:
            self.theme()
        if not self.isVisible() or self.isMinimized():
            return
        if date.today() != self.today:
            if self.day == self.today and self.through is None:
                self.day = date.today()
            self.today = date.today()
            self.reload()
        elif self.recorder and self.recorder.recording:
            self.reload()

    def sync(self):
        active = bool(self.recorder and self.recorder.recording)
        tr = self.tr_text
        error = self.recorder.error if self.recorder else ''
        if error and self.options.language=='en' and hasattr(self.recorder,'english_error'):
            error = self.recorder.english_error or error
        available = self.tray.available()
        if (active,error,available) == self.previous:
            return
        self.previous = active,error,available
        self.tray.status(active)
        self.logo.setPixmap(self.tray.icons[1].pixmap(38,38))
        self.state.setText((tr('●  در حال ثبت','●  Recording') if active else tr('ثبت خاموش است','Recording off'))
                           if self.recorder else tr('نسخهٔ نمایشی','Demo mode'))
        self.record.setText(tr('خاموش کردن ثبت','Stop recording') if active else tr('روشن کردن ثبت','Start recording'))
        self.record.setProperty('active',active)
        self.record.style().unpolish(self.record)
        self.record.style().polish(self.record)
        self.notice.setText(error)
        self.notice.setVisible(bool(error))
        if error and not self.isVisible():
            self.reveal()
        self.hint.setText((tr('بستن پنجره، ثبت را متوقف نمی‌کند.   •   کلیک روی آیکون کنار ساعت برای روشن و خاموش کردن ثبت',
                               'Closing the window keeps recording active. Click the tray icon to toggle recording.')
                           if available else tr('آیکون کنار ساعت در دسترس نیست. با بستن پنجره برنامه متوقف می‌شود.',
                                                'No tray available. Closing this window exits Rooznegar.'))
                          if self.recorder else tr('داده‌های نمایشی  •  هیچ فعالیتی ثبت نمی‌شود.',
                                                   'Demo data  •  No activity is being recorded.'))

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
        if self.through is not None:
            return self.pick_range()
        dialog = W.QDialog(self)
        dialog.setWindowTitle(self.tr_text('انتخاب روز','Select a day'))
        calendar = W.QCalendarWidget()
        calendar.setLocale(self.tr_text(FA,C.QLocale('en_US')))
        if self.options.language=='fa':
            calendar.setCalendar(JALALI)
        calendar.setFirstDayOfWeek(Qt.DayOfWeek(self.options.week_start+1))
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
        length = (self.through-self.day).days+1 if self.through else 7 if self.weekly else 1
        delta = timedelta(days=length*direction)
        try:
            self.navigate(self.day+delta,self.weekly,self.through+delta if self.through else None)
        except OverflowError:
            return

    def navigate(self, day, weekly=None, through=None):
        if not (1971 <= day.year <= 9998) or (through and not day <= through <= date(9998,12,31)):
            return
        self.through = through
        self.day = day
        if weekly is not None:
            self.weekly = weekly
        self.selection = Selection()
        with C.QSignalBlocker(self.query):
            self.query.clear()
        self.reload(force=True)

    def reload(self, force=False):
        report = self.journal.report(self.day, self.weekly,self.through,self.options.week_start)
        if not force and self.data == report:
            return
        self.data = report
        days = report['days']
        self.daily.setChecked(not self.weekly and self.through is None)
        self.week.setChecked(self.weekly)
        self.range_button.setChecked(self.through is not None)
        if len(days)>1:
            fmt = lambda d: persian_day(d) if self.options.language=='fa' else d
            self.date_btn.setText(fmt(days[0])+self.tr_text(' تا ','  –  ')+fmt(days[-1]))
        else:
            self.date_btn.setText(self.tr_text(persian_day(days[0],'dddd، d MMMM yyyy'),
                                               C.QLocale('en_US').toString(C.QDate.fromString(days[0],Qt.DateFormat.ISODate),'ddd, dd MMM yyyy')))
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
        self.all.setText(self.tr_text(f'انتخاب همه   ({chosen} از {count} عنوان)',f'Select all   ({chosen} of {count} titles)'))
        self.render()

    def sort(self, column):
        header = self.table.horizontalHeader()
        descending = (self.model.order or (None,True)) == (self.model.cols[column], False)
        order = Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder
        selected = self.selected_row()
        self.model.sort(column,order)
        self.restore_selection(selected)
        header.setSortIndicator(column,order)
        header.setSortIndicatorShown(True)

    def selected_row(self):
        if self.tabs.currentIndex()!=0 or 'start' not in self.model.cols:
            return None
        indexes = self.table.selectionModel().selectedRows()
        if len(indexes)==1 and 0 <= indexes[0].row() < len(self.model.rows):
            return self.model.rows[indexes[0].row()]
        return None

    def restore_selection(self, selected):
        if selected and self.tabs.currentIndex()==0:
            for index,row in enumerate(self.model.rows):
                if row['id']==selected['id'] and row['begin_ts']==selected['begin_ts']:
                    flags = C.QItemSelectionModel.SelectionFlag
                    self.table.selectionModel().setCurrentIndex(
                        self.model.index(index,0),flags.ClearAndSelect | flags.Rows)
                    break
        self.update_delete()

    def update_delete(self):
        selected = self.selected_row()
        live = selected is not None and self.journal.is_live(selected)
        enabled = selected is not None and not live
        self.delete_button.setVisible(self.tabs.currentIndex()==0)
        self.delete_button.setEnabled(enabled)
        self.delete_key.setEnabled(enabled)
        self.delete_button.setToolTip(
            self.tr_text('برای حذف بازهٔ جاری ابتدا ثبت را متوقف کنید.','Stop recording to delete the current interval.')
            if live else self.tr_text('یک بازه را انتخاب کنید و Delete را بزنید.','Select an interval and press Delete.'))

    def delete_selected(self):
        row = self.selected_row()
        if row is None or self.journal.is_live(row):
            return
        tr = self.tr_text
        msg = W.QMessageBox(self)
        msg.setWindowTitle(self.delete_button.text())
        msg.setIcon(W.QMessageBox.Icon.Warning)
        msg.setTextFormat(Qt.TextFormat.PlainText)
        msg.setText(tr('این بازه برای همیشه حذف شود؟','Permanently delete this interval?'))
        day = tr(persian_day(row['day']),row['day'])
        msg.setInformativeText(f"{row['app']}  •  {row['title'][:180]}\n{day}\n"
                               f"\u2066{row['start']} – {row['end']}\u2069")
        confirm = msg.addButton(tr('حذف','Delete'),W.QMessageBox.ButtonRole.DestructiveRole)
        cancel = msg.addButton(tr('انصراف','Cancel'),W.QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(cancel)
        msg.setEscapeButton(cancel)
        msg.exec()
        if msg.clickedButton() != confirm:
            return
        try:
            removed = self.journal.delete_row(row)
        except Exception as error:
            W.QMessageBox.warning(self,msg.windowTitle(),str(error))
            return
        self.table.clearSelection()
        self.reload(force=True)
        self.statusBar().showMessage(
            tr('بازه حذف شد.','Interval deleted.') if removed else
            tr('بازه تغییر کرده است. چیزی حذف نشد.','The interval changed. Nothing was deleted.'),4000)

    def render(self):
        rows = self.visible_rows
        days = self.data['days']
        apps = len({r['app'] for r in rows})
        titles = len({(r['app'],r['title']) for r in rows})
        self.caption.setText(self.tr_text('مجموع زمان ثبت‌شده','Total time') if len(rows)==len(self.data['rows'])
                             else self.tr_text('مجموع زمان انتخاب‌شده','Selected time'))
        self.total.setText(duration(sum(r['seconds'] for r in rows)))
        self.counts.setText(self.tr_text(f'{apps} برنامه   •   {titles} عنوان   •   {len(rows)} بازه',
                                          f'{apps} apps   •   {titles} titles   •   {len(rows)} intervals'))
        self.chart.populate(rows,days)
        self.save.setEnabled(bool(rows))
        self.empty.setVisible(not rows)
        self.empty.setText(self.tr_text('نتیجه‌ای پیدا نشد. فیلترها را بازنشانی کنید.','No results. Try resetting the filters.')
                           if self.data['rows'] else self.tr_text('برای این تاریخ هنوز بازه‌ای ثبت نشده است.',
                                                                  'No intervals recorded for these dates.'))
        self.table.setVisible(bool(rows))
        scroll = self.table.verticalScrollBar().value()
        old = self.model.cols
        selected = self.selected_row()
        self.model.update_rows(rows,len(days)>1,self.tabs.currentIndex())
        if old != self.model.cols:
            header = self.table.horizontalHeader()
            header.setSortIndicatorShown(False)
            for idx,key in enumerate(self.model.cols):
                stretch = key == ('title' if 'title' in self.model.cols else 'app')
                header.setSectionResizeMode(idx,SIZE.Stretch if stretch else SIZE.Interactive)
                if not stretch:
                    self.table.setColumnWidth(idx,{'app':144,'day':146,'count':112}.get(key,96))
            header.setMinimumSectionSize(86)
        self.restore_selection(selected)
        self.table.verticalScrollBar().setValue(scroll)

    def export(self):
        rows = list(self.model.rows if self.tabs.currentIndex()==0 else self.visible_rows)
        days = self.data['days']
        name = 'Rooznegar-'+days[0]+('-'+days[-1] if self.through else '-week' if self.weekly else '')+'.xlsx'
        folder = C.QStandardPaths.writableLocation(C.QStandardPaths.StandardLocation.DocumentsLocation)
        path,_ = W.QFileDialog.getSaveFileName(self,self.tr_text('ذخیرهٔ گزارش','Save report'),str(Path(folder)/name),'Excel (*.xlsx)')
        if not path:
            return
        if not path.lower().endswith('.xlsx'):
            path += '.xlsx'
            if Path(path).exists() and W.QMessageBox.question(self,self.windowTitle(),self.tr_text('فایل قبلی جایگزین شود؟','Replace the existing file?')) != W.QMessageBox.StandardButton.Yes:
                return
        try:
            output = C.QSaveFile(path)
            data = workbook(rows,days,self.options.language)
            if (not output.open(C.QIODevice.OpenModeFlag.WriteOnly) or
                    output.write(data) != len(data) or not output.commit()):
                raise OSError(output.errorString())
            self.statusBar().showMessage(self.tr_text('ذخیره شد  •  ','Saved  •  ')+path,6000)
        except Exception as error:
            W.QMessageBox.warning(self,self.tr_text('خطا در ذخیرهٔ گزارش','Could not save report'),str(error))
