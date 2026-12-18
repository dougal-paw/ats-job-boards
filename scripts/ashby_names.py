#!/usr/bin/env python3
"""Fetch display names for Ashby boards from the <title> of jobs.ashbyhq.com/<slug> (allowed by robots.txt).
Reads only the first 32 KB of each page. Usage: python scripts/ashby_names.py boards.csv. Output: names/ashby.json {slug: name}. Resumable."""
import csv, json, os, re, sys, time, urllib.request, html
from concurrent.futures import ThreadPoolExecutor
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "names", "ashby.json")
names = json.load(open(OUT)) if os.path.exists(OUT) else {}
slugs = [r["slug"] for r in csv.DictReader(open(sys.argv[1])) if r["ats"] == "ashby" and r["slug"] not in names]
print(len(slugs), "to fetch", flush=True)
def get(slug):
    try:
        req = urllib.request.Request(f"https://jobs.ashbyhq.com/{slug}", headers={"User-Agent": "DougalPawBot/1.0 (+https://dougalpaw.com/; ats-job-boards dataset)"})
        with urllib.request.urlopen(req, timeout=30) as r: head = r.read(32768).decode("utf-8", "ignore")
        m = re.search(r"<title>([^<]*)</title>", head)
        t = html.unescape(m.group(1)).strip() if m else ""
        t = re.sub(r"\s+Jobs$", "", t)
        time.sleep(0.5); return slug, t
    except Exception as e:
        time.sleep(1); return slug, None
with ThreadPoolExecutor(2) as ex:
    for i, (s, t) in enumerate(ex.map(get, slugs)):
        if t is not None: names[s] = t
        if i % 100 == 0:
            json.dump(names, open(OUT, "w"), ensure_ascii=False); print(i, s, t, flush=True)
json.dump(names, open(OUT, "w"), ensure_ascii=False); print("done", len(names))
