"""Render static and interactive calendars from the same reviewed JSON."""
import calendar
import json
import re
import sys
from datetime import date, datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlparse

WEEK = '月火水木金土日'
GROUPS = {'q': '🩷 Qu♡Aly', 'r': '💜 ЯiM:MiR'}
OFFICIAL = {'q': 'https://x.com/qualy_info', 'r': 'https://x.com/RiMMiR_official'}
DATA_PATTERN = r'const data=(.*?),tables=(.*?),images=(.*?);let filter'
STATIC_PATTERN = r'(<div id="static-view">).*?(?=<div id="interactive-view")'
STAMP_PATTERN = r'(<header><h1>推し活カレンダー</h1><p class="muted">).*?(</p></header>)'
calendar.setfirstweekday(calendar.MONDAY)

def read_embedded(html):
    found = re.search(DATA_PATTERN, html, re.S)
    if not found:
        raise ValueError('Missing embedded calendar data')
    return dict(zip(('events', 'tables', 'images'), map(json.loads, found.groups())))

def valid_url(value):
    url = urlparse(value)
    return url.scheme == 'https' and url.hostname and not url.username and not url.password

def validate(payload, current):
    events, tables, images = (payload[k] for k in ('events', 'tables', 'images'))
    if not events or len(events) > 5000 or not isinstance(tables, dict) or not isinstance(images, dict):
        raise ValueError('Unexpected calendar data shape')
    ids = set()
    for event in events:
        if (not isinstance(event, list) or len(event) not in (8, 9) or
            not all(isinstance(s, str) for s in event)):
            raise ValueError(f'Invalid event: {event!r}')
        day, group, title, venue, times, price, key, url = event[:8]
        date.fromisoformat(day)
        if group not in ('q', 'r', 'b') or not title.strip() or not key or key in ids:
            raise ValueError(f'Missing or duplicated event ID: {key}')
        if url and not valid_url(url):
            raise ValueError(f'Invalid ticket URL: {url}')
        ids.add(key)
    if any(e[6] not in ids for e in current['events']):
        raise ValueError('Existing event removed; retain it and record an explicit change or cancellation')
    if not current['tables'].keys() <= tables.keys() or not current['images'].keys() <= images.keys():
        raise ValueError('Existing timetable or timetable link removed')
    for key, sections in tables.items():
        if not sections or key not in ids:
            raise ValueError(f'Missing event or empty timetable: {key}')
        for name, rows in sections:
            if not isinstance(name, str) or not rows or any(
                not isinstance(row, list) or len(row) != 3 or not all(isinstance(x, str) for x in row)
                for row in rows
            ):
                raise ValueError(f'Invalid timetable: {key}')
    if any(key not in ids or not valid_url(url) for key, url in images.items()):
        raise ValueError('Invalid timetable image link')

def a(label, url, css='link'):
    return f'<a class="{css}" href="{escape(url)}" target="_blank" rel="noopener">{escape(label)}</a>'

def article(event, tables, images):
    day, tag, title, venue, times, price, key, url, *note = event
    relevant = [g for g in GROUPS if tag in (g, 'b')]
    s = ['<article class="detail">']
    s += [f'<span class="tag {g}">{GROUPS[g]}</span>' for g in relevant]
    s += [f'<h3>{escape(title)}</h3>', f'<p>会場：{escape(venue)}</p>', f'<p>開場／開演：{escape(times)}</p>', f'<p>料金：{escape(price)}</p>']
    if note and note[0]:
        s.append(f'<p class="note">{escape(note[0])}</p>')
    if key in tables:
        s.append('<h3>タイムテーブル</h3>')
        for name, rows in tables[key]:
            s.append(f'<p class="muted">{escape(name)}</p><table><thead><tr><th>出演時間</th><th>グループ</th><th>特典会・物販</th></tr></thead><tbody>')
            for row in rows:
                css = 'q' if '🩷' in row[1] else 'r' if '💜' in row[1] else ''
                s.append(f'<tr class="{css}">' + ''.join(f'<td>{escape(cell)}</td>' for cell in row) + '</tr>')
            s.append('</tbody></table>')
    else:
        s.append('<p class="muted">タイムテーブル：未取得</p>')
    s.append('<div class="links">')
    if key in images:
        s.append(a('公式タイテ画像', images[key]))
    if url:
        s.append(a('チケット案内', url))
    s.extend(a(GROUPS[g][0] + ' 公式X', OFFICIAL[g]) for g in relevant)
    return ''.join(s) + '</div></article>'

def month_range(first, last):
    for v in range(first.year*12+first.month-1, last.year*12+last.month):
        yield (v//12, v%12+1)

def static_view(events, tables, images, today):
    by_day = {}
    for row in events:
        by_day.setdefault(row[0], []).append(row)
    start, end = date.fromisoformat(min(by_day)), max(today, date.fromisoformat(max(by_day)))
    if (end-start).days > 3660:
        raise ValueError('Calendar date range unexpectedly large')
    months = list(month_range(start, end))
    s = []
    for y, m in months:
        prefix = f'{y:04d}-{m:02d}'
        count = sum(len(rs) for k, rs in by_day.items() if k.startswith(prefix))
        s.append(f'<section class="card static-month" id="month-{prefix}"><div class="month-heading"><h2>{y}年 {m}月</h2><span class="muted">{count}公演・暫定含む</span></div><div class="static-grid">')
        s.extend(f'<div class="weekday">{w}</div>' for w in WEEK)
        for week in calendar.monthcalendar(y,m):
            for col, d in enumerate(week):
                if not d:
                    s.append('<div class="blank"></div>')
                    continue
                k = f'{prefix}-{d:02d}'
                rows = by_day.get(k, [])
                q = any(e[1] != 'r' for e in rows)
                r = any(e[1] != 'q' for e in rows)
                dots = ('🩷' if q else '') + ('💜' if r else '')
                css = 'day'+ (' sat' if col==5 else ' sun' if col==6 else '') + (' selected' if k==today.isoformat() else '')
                cnt = str(len(rows))+'件'+(' ▤' if any(e[6] in tables for e in rows) else '') if rows else ''
                body = f'<span>{d}</span><span class="dots">{dots}</span><span class="count">{cnt}</span>'
                if rows:
                    css += ' eventday' if q and r else ' qday' if q else ' rday'
                    s.append(f'<a class="{css}" href="#date-{k}" aria-label="{k} {len(rows)}公演">{body}</a>')
                else:
                    s.append(f'<div class="{css}">{body}</div>')
        s.append('</div><p class="muted">🩷 キュアリー　💜 リムミル　▤ タイテあり</p><nav class="monthnav" aria-label="月移動">')
        s.extend(f'<a class="link" href="#month-{yy:04d}-{mm:02d}">{yy}年{mm}月</a>' for yy,mm in months if (yy,mm)!=(y,m))
        s.append('</nav></section>')
        for k, rows in sorted(by_day.items()):
            if not k.startswith(prefix):
                continue
            d = date.fromisoformat(k)
            s.append(f'<section id="date-{k}" class="card static-date"><div class="month-heading"><h2>{m}月{d.day}日（{WEEK[d.weekday()]}）</h2><a class="static-jump" href="#month-{prefix}">カレンダーへ ↑</a></div>')
            s.extend(article(e,tables,images) for e in rows)
            s.append('</section>')
    return ''.join(s)+'</div>\n'

def literal(value):
    # Script context, not HTML text. Escape '<' to prevent prematurely ending script.
    return json.dumps(value, ensure_ascii=False, separators=(',',':')).replace('<',r'\u003c').replace('\u2028',r'\u2028').replace('\u2029',r'\u2029')

def render(html, payload):
    current=read_embedded(html)
    validate(payload, current)
    events = sorted(payload['events'], key=lambda row: row[0])
    tables, images = payload['tables'], payload['images']
    day = date.fromisoformat(payload['updated'])
    html, count = re.subn(STATIC_PATTERN, lambda m: m[1]+static_view(events,tables,images,day), html, count=1, flags=re.S)
    if count != 1: raise ValueError('Static view not found')
    html, count = re.subn(STAMP_PATTERN, lambda m: m[1]+day.strftime('%Y/%m/%d')+' 一部更新（未確認の予定を含む）'+m[2], html, count=1, flags=re.S)
    if count != 1: raise ValueError('Update caption not found')
    result,num = re.subn(DATA_PATTERN,lambda _:f'const data={literal(events)},tables={literal(tables)},images={literal(images)};let filter',html,count=1,flags=re.S)
    if num != 1 or '</html>' not in result: raise ValueError('Interactive view not found')
    return result

if __name__ == '__main__':
    root=Path(__file__).resolve().parent.parent
    page=root/'index.html'
    html=page.read_text()
    if len(sys.argv)>1 and sys.argv[1]=='--extract':
        print(json.dumps(read_embedded(html), ensure_ascii=False, indent=2))
    else:
        data=json.loads((root/'calendar-data.json').read_text())
        result=render(html,data)
        if '--check' in sys.argv:
            if result != html: sys.exit('Generated index.html is out of date')
        else:
            page.write_text(result)
