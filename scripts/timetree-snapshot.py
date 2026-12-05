"""Read the two explicitly configured public calendars; never modify the site."""
import argparse
import json
import re
import subprocess
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
from urllib.parse import urlparse

from icalendar import Calendar

JST = ZoneInfo("Asia/Tokyo")
SOURCES = {"q": "qualy", "r": "rimmir_info"}
TIME = r"(?:[01]?\d|2[0-3]):[0-5]\d"
PAIR = re.compile(rf"{TIME}(?:\s*[~〜～–−-]\s*{TIME})?")
HOSTS = ("ticketdive.com", "t-dv.com", "tiget.net", "livepocket.jp", "myth.ltd",
         "x.com", "timetreeapp.com", "ramen-expo.com")

def links(value, description):
    candidates = [value] + re.findall(r"(?:https://)?(?:[\w-]+\.)+[a-z]{2,}/[^\s<>）)】]+", description)
    result = []
    for raw in candidates:
        if not raw:
            continue
        url = raw if raw.startswith("https://") else "https://" + raw
        parsed = urlparse(url)
        if parsed.hostname in HOSTS and not parsed.username and not parsed.password and url not in result:
            result.append(url)
    return result

def read(path, group, today):
    result = []
    for event in Calendar.from_ical(path.read_bytes()).walk("VEVENT"):
        start = event.decoded("DTSTART")
        if isinstance(start, datetime):
            start = start.astimezone(JST).date() if start.tzinfo else start.date()
        if not isinstance(start, date) or start < today:
            continue
        title = str(event.get("SUMMARY", "")).strip()
        venue = str(event.get("LOCATION", "")).strip()
        if not title or re.fullmatch(r"[\W_]*ライブ予定[\W_]*", title):
            continue
        description = str(event.get("DESCRIPTION", "")).replace("：", ":")
        find = lambda name: re.search(rf"(?i)\b{name}\s*:?\s*({TIME})", description)
        open_time, start_time = find("OPEN"), find("START")
        get = lambda marker: [m.group() for ln in description.splitlines() if ln.lstrip().startswith(marker) for m in PAIR.finditer(ln)]
        status = str(event.get("STATUS", "")).upper()
        result.append(dict(date=start.isoformat(), group=group, title=title, venue=venue,
                           doors=open_time[1] if open_time else "", start=start_time[1] if start_time else "",
                           performance=get("🎤"), meet=get("📸"), links=links(str(event.get("URL", "")),description),
                           status="cancelled" if status=="CANCELLED" else "unreviewed",
                           source="https://timetreeapp.com/public_calendars/"+SOURCES[group]))
    if not result:
        raise ValueError(f"{SOURCES[group]}: no named future events; existing calendar unchanged")
    return sorted(result,key=lambda r:(r["date"],r["title"]))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--exporter", default="timetree-exporter")
    args=parser.parse_args()
    today=datetime.now(JST).date()
    with TemporaryDirectory() as tmp:
        rows=[]
        for group, slug in SOURCES.items():
            path=Path(tmp)/(slug+".ics")
            subprocess.run([args.exporter,"--public-calendar","-c",slug,"-o",str(path)],
                           check=True,timeout=90,stdin=subprocess.DEVNULL)
            got=read(path,group,today)
            print(f"{slug}: {len(got)} named future events")
            rows.extend(got)
    args.output.write_text(json.dumps({"checked_jst":datetime.now(JST).isoformat(timespec="seconds"),"events":rows},ensure_ascii=False,indent=2)+"\n")

if __name__=="__main__":
    main()
