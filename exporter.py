from datetime import datetime
from io import BytesIO
import xlsxwriter


def pale(rgb):
    return '#' + ''.join('%02x' % round(255 * .86 + int(rgb[i:i+2], 16) * .14) for i in (1,3,5))


def workbook(rows, days, language='fa'):
    en = language == 'en'
    terms = {'بازه‌ها':'Intervals','برنامه‌ها':'Apps','عنوان‌ها':'Titles','روز':'Date','شروع':'Start',
             'پایان':'End','برنامه':'Application','عنوان پنجره یا تب':'Window or tab title',
             'مدت':'Duration','تعداد بازه‌ها':'Intervals','مجموع زمان ردیف‌های نمایان':'Visible duration'}
    def tr(s):
        return terms.get(s,s) if en else s
    output = BytesIO()
    with xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_formulas': False,
                                       'strings_to_urls': False}) as book:
        def fmt(**opts):
            return book.add_format(dict(font_name='Arial', font_size=11, valign='vcenter',
                                        font_color='#19354A', **opts))
        banner = book.add_format(dict(font_name='Arial', font_size=15, bold=True,
                                      bg_color='#123E45', font_color='white', align='left' if en else 'right',
                                      valign='vcenter', indent=1))
        header = fmt(bg_color='#DDEDEA', bold=True, align='left' if en else 'right', indent=2)
        total = fmt(bg_color='#DBF4EC', bold=True, align='left' if en else 'right', indent=1)
        elapsed = fmt(bg_color='#DBF4EC', num_format='[h]:mm:ss', bold=True, align='center')
        styles = {}

        def style(row, mask=None):
            key = row['color'], mask
            if key not in styles:
                props = dict(bg_color=pale(row['color']), align='center' if mask else 'left' if en else 'right')
                if mask:
                    props.update(num_format=mask)
                else:
                    props.update(indent=1)
                styles[key] = fmt(**props)
            return styles[key]

        def sheet(name, labels, widths, count):
            name = tr(name)
            ws = book.add_worksheet(name)
            if not en:
                ws.right_to_left()
            ws.hide_gridlines(2)
            ws.set_default_row(24)
            ws.set_row(0, 36)
            period = days[0] if len(days) == 1 else days[0] + (' to ' if en else '   تا   ') + days[-1]
            ws.merge_range(0, 0, 0, len(labels)-1, ('Rooznegar' if en else 'روزنگار') + f'   •   {name}     |     {period}', banner)
            for i, (label, width) in enumerate(zip(labels, widths)):
                ws.set_column(i, i, width)
                ws.write_string(2, i, tr(label), header)
            ws.freeze_panes(3, 0)
            ws.autofilter(2, 0, count+2, len(labels)-1)
            ws.merge_range(1, 0, 1, len(labels)-2, tr('مجموع زمان ردیف‌های نمایان'), total)
            col = chr(ord('A') + len(labels) - 1)
            ws.write_formula(1, len(labels)-1, f'=SUBTOTAL(109,{col}4:{col}{count+3})',
                             elapsed, sum(r['seconds'] for r in rows)/86400)
            ws.set_landscape()
            ws.fit_to_pages(1, 0)
            ws.repeat_rows(0, 2)
            return ws

        detail = sheet('بازه‌ها', ['روز', 'شروع', 'پایان', 'برنامه', 'عنوان پنجره یا تب', 'مدت'],
                       [17, 15, 15, 24, 66, 18], len(rows))
        for i, row in enumerate(rows, 3):
            detail.write_datetime(i, 0, datetime.fromisoformat(row['day']), style(row, 'yyyy-mm-dd'))
            for j, field in enumerate(('start','end'), 1):
                h, m, s = map(int, row[field].split(':'))
                detail.write_number(i, j, (h*3600+m*60+s)/86400, style(row, '[hh]:mm:ss'))
            detail.write_string(i, 3, row['app'], style(row))
            detail.write_string(i, 4, row['title'], style(row))
            detail.write_number(i, 5, row['seconds']/86400, style(row, '[h]:mm:ss'))

        for by_title in (False, True):
            groups = {}
            for row in rows:
                key = (row['app'], row['title'] if by_title else '')
                values = groups.setdefault(key, [row, 0, 0])
                values[1] += 1
                values[2] += row['seconds']
            labels = ['برنامه'] + (['عنوان پنجره یا تب'] if by_title else []) + ['تعداد بازه‌ها', 'مدت']
            summary = sheet('عنوان‌ها' if by_title else 'برنامه‌ها', labels,
                            [30, 70, 18, 22] if by_title else [40, 22, 24], len(groups))
            for i, (row, count, seconds) in enumerate(sorted(groups.values(), key=lambda v:-v[2]), 3):
                summary.write_string(i, 0, row['app'], style(row))
                if by_title:
                    summary.write_string(i, 1, row['title'], style(row))
                summary.write_number(i, len(labels)-2, count, style(row, '0'))
                summary.write_number(i, len(labels)-1, seconds/86400, style(row, '[h]:mm:ss'))
    return output.getvalue()
