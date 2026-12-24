"""Rooznegar color systems and native Qt glass surfaces."""
from dataclasses import dataclass
from pathlib import Path
from qt import C, G, W, Qt


@dataclass(frozen=True)
class Theme:
    fa: str
    en: str
    bg: str
    card: str
    ink: str
    muted: str
    accent: str
    secondary: str
    on: str = '#ffffff'

    @property
    def dark(self):
        return G.QColor(self.bg).lightness() < 130


THEMES = {
    'lagoon': Theme('فیروزه‌ای','Turquoise','#e0f2f2','#ffffff','#0b3442','#426373','#006e70','#64afee'),
    'gold': Theme('مشکی طلایی','Black & Gold','#100f10','#211e1a','#fff5de','#ccbea4','#f2c566','#cb7c29','#211709'),
    'dark': Theme('تاریک','Midnight','#0e1424','#1b2539','#eff5ff','#bdcbe3','#99baff','#8669e2','#10203d'),
    'contrast': Theme('کنتراست بالا','High Contrast','#000000','#000000','#ffffff','#ffffff','#ffef00','#00ffff','#000000'),
    'milkshake': Theme('میلک‌شیک','Milkshake','#ffe7ef','#fff9f7','#502339','#845066','#ad285c','#faad68'),
    'ocean': Theme('اقیانوس','Deep Ocean','#051d32','#0f344d','#edfdff','#b2d7e4','#63e2fe','#2873f4','#062b43'),
    'orchid': Theme('ارکیده','Orchid','#efeaff','#fffaff','#301b55','#685581','#7035bb','#ec85cd'),
    'forest': Theme('جنگل','Forest','#0c211b','#18382e','#f2fff6','#b2d5bf','#80e5a4','#8cbb41','#0b321d'),
    'clay': Theme('سفال','Terracotta','#f8e9da','#fffbf5','#40271c','#805945','#a63f20','#ebaf41'),
    'arctic': Theme('قطبی','Arctic','#e5eefc','#fdfefe','#162e4d','#465e7b','#1b56b4','#49ccd9'),
    'berry': Theme('تمشک','Blackberry','#270f2a','#402041','#ffeffd','#efc1e1','#ff9cd4','#8660ec','#431332'),
    'matcha': Theme('ماچا','Matcha','#eaf0d6','#fffff6','#283419','#56673d','#47691f','#c9ac42'),
    'ember': Theme('اخگر','Ember','#211515','#382625','#fff0e6','#edc4b1','#ff9667','#e14566','#2d1209'),
    'graphite': Theme('گرافیت','Graphite','#15191b','#272c30','#f4f7fa','#c3ced6','#c4d8e2','#7495aa','#1a262e'),
    'iris': Theme('زنبق','Iris','#171632','#2b2652','#f5f3ff','#cdc9f9','#c0aaff','#55b8ff','#241443'),
}


def effective(name):
    if name == 'auto':
        name = 'dark' if W.QApplication.palette().window().color().lightness()<130 else 'lagoon'
    return THEMES[name]


def translucent(hex_color, opacity):
    c = G.QColor(hex_color)
    return f'rgba({c.red()},{c.green()},{c.blue()},{opacity})'


def blend(a,b,percent):
    x,y = G.QColor(a),G.QColor(b)
    return G.QColor(*(round(i+(j-i)*percent/100) for i,j in
                      zip(x.getRgb()[:3],y.getRgb()[:3]))).name()


def load_fonts():
    if getattr(load_fonts,'done',False):
        return
    for font in sorted(Path(__file__).with_name('fonts').glob('*.ttf')):
        G.QFontDatabase.addApplicationFont(str(font))
    load_fonts.done = True


class Backdrop(W.QWidget):
    theme = THEMES['lagoon']
    glass = True

    def paintEvent(self,event):
        p = G.QPainter(self)
        p.fillRect(self.rect(),G.QColor(self.theme.bg))
        if self.glass:
            w,h = self.width(), self.height()
            for x,y,r,c,alpha in [(0.92,0.02,.56,self.theme.accent,78),
                                  (.12,.1,.48,self.theme.secondary,104),
                                  (.57,1.12,.52,self.theme.secondary,68)]:
                grad = G.QRadialGradient(C.QPointF(x*w,y*h),r*w)
                tint = G.QColor(c)
                tint.setAlpha(alpha)
                grad.setColorAt(0,tint)
                tint.setAlpha(0)
                grad.setColorAt(1,tint)
                p.fillRect(self.rect(),grad)
        p.end()


def style(t, glass, size, compact=False):
    high = t is THEMES['contrast']
    edge = t.ink if high else blend(t.card,t.ink,19)
    soft = blend(t.card,t.accent,8)
    surface = translucent(t.card,202 if glass and not high else 255)
    stroke = translucent('#ffffff',50 if t.dark else 225) if glass and not high else edge
    row = translucent(t.accent,11 if not high else 0)
    button_hover = blend(t.card,t.accent,15)
    line_height = 19 if compact else 23
    icon = "check-dark.png" if t.dark else "check-light.png"
    check = Path(__file__).with_name(icon).as_posix()
    return f"""
    QWidget {{font-family:"Vazirmatn";color:{t.ink};font-size:{size}px}}
    QDialog, QMessageBox,QCalendarWidget,QStatusBar {{background:{t.card}}}
    QFrame#panel {{background:{surface};border:1px solid {stroke};border-radius:17px}}
    QLabel#brand {{font-weight:700;font-size:{size+12}px}}
    QLabel#section {{font-weight:700;font-size:{size+2}px}}
    QLabel#total {{font-weight:700;font-size:{size+26}px}}
    QLabel#muted {{color:{t.muted};font-size:{size-1}px}}
    QLabel#notice {{background:#ffecd0;color:#763708;padding:8px;border-radius:7px}}
    QPushButton,QLineEdit,QSpinBox,QDateEdit,QDateTimeEdit,QTimeEdit,QComboBox {{
        background:{surface}; border:1px solid {edge}; border-radius:9px;
        padding:6px 11px; min-height:{line_height}px; selection-background-color:{t.accent};
        selection-color:{t.on}}}
    QComboBox,QSpinBox,QDateEdit,QDateTimeEdit,QTimeEdit {{background:{soft};padding:5px 20px}}
    QPushButton:hover,QLineEdit:focus,QPushButton:focus,QComboBox:focus,QSpinBox:focus
        {{background:{button_hover};border:1px solid {t.accent}}}
    QPushButton#themeTile {{min-height:76px;max-height:76px;padding:0;border:none}}
    QPushButton:checked,QPushButton#record,QPushButton#apply {{
        background:{t.accent};color:{t.on};border-color:{t.accent};font-weight:700}}
    QPushButton#record[active="true"],QPushButton#danger {{background:#b52845;color:white;border-color:#b52845}}
    QPushButton#reset {{background:transparent;border:none;padding:4px;font-size:{size-1}px;color:{t.accent}}}
    QPushButton#export {{color:{t.accent};border-color:{t.accent};font-weight:700}}
    QPushButton#deleteRow:enabled {{color:{'#ff99ab' if t.dark else '#a01436'};border-color:{'#eb8195' if t.dark else '#d897a4'}}}
    QPushButton#deleteRow:enabled:hover {{background:#b52845;color:white}}
    QPushButton:disabled,QPushButton#export:disabled,QPushButton#record:disabled {{
        color:{t.muted};background:{soft};border-color:{edge}}}
    QFrame#fontControls {{background:{soft};border:1px solid {edge};border-radius:13px}}
    QSpinBox#fontSize {{background:transparent;border:1px solid transparent;border-radius:7px;
        min-height:34px;padding:0;font-size:18px;font-weight:700;color:{t.ink}}}
    QSpinBox#fontSize:focus {{background:{t.card};border-color:{t.accent}}}
    QPushButton#fontStep {{min-height:34px;padding:0;border-radius:9px;background:{t.card};
        border:1px solid {edge};color:{t.accent}}}
    QPushButton#fontStep:hover,QPushButton#fontStep:focus {{
        border-color:{t.accent};background:{button_hover}}}
    QPushButton#fontStep:pressed {{background:{t.accent};color:{t.on}}}
    QPushButton#fontStep:disabled {{background:transparent;border-color:transparent;
        color:{blend(soft,t.ink,36)}}}
    QAbstractItemView {{background:{t.card}; color:{t.ink};selection-background-color:{t.accent};selection-color:{t.on}}}
    QTreeWidget,QTableView {{background:transparent;alternate-background-color:{row};border:0}}
    QTreeWidget::item {{height:{line_height+10}px}}
    QTreeWidget::item:selected {{background:{soft};color:{t.ink}}}
    QTreeWidget {{font-size:{size-1}px}}
    QTableView::item {{padding:3px 6px}}
    QHeaderView {{background:transparent}}
    QHeaderView::section {{background:{soft};border:0;padding:7px;color:{t.muted};font-weight:500}}
    QTabBar::tab {{background:transparent;padding:7px 13px;color:{t.muted};border-bottom:3px solid transparent}}
    QTabBar::tab:selected {{color:{t.accent};border-bottom-color:{t.accent};font-weight:700}}
    QTabWidget::pane {{border:1px solid {edge};border-radius:12px}}
    QMenu {{background:{t.card};border:1px solid {edge};padding:6px}}
    QMenu::item {{padding:8px 24px}}
    QMenu::item:selected {{background:{soft}}}
    QCheckBox {{spacing:8px}}
    QTreeWidget::indicator,QCheckBox::indicator {{width:14px;height:14px;border-radius:4px;
        background:{t.card};border:1px solid {t.muted}}}
    QTreeWidget::indicator:checked,QCheckBox::indicator:checked {{
        background:{t.accent};border:1px solid {t.accent};image:url({check})}}
    QTreeWidget::indicator:indeterminate {{background:{blend(t.card,t.accent,45)};border:1px solid {t.accent}}}
    QScrollBar:vertical {{background:transparent;width:9px;margin:0}}
    QScrollBar::handle:vertical {{background:{blend(t.card,t.ink,32)};border-radius:4px;min-height:28px}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0}}
    QCalendarWidget QWidget#qt_calendar_navigationbar {{background:{soft}}}
    QCalendarWidget QToolButton {{color:{t.ink};background:{soft}}}
    QCalendarWidget QTableView {{background:{t.card};alternate-background-color:{soft}}}
    """
