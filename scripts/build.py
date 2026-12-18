#!/usr/bin/env python3
"""Rebuild boards.csv and stats.json from the public daily snapshot of Greenhouse, Ashby and Lever job boards."""
import csv, gzip, io, json, os, sys, urllib.request
from collections import Counter, defaultdict

SNAPSHOT = "https://api.apify.com/v2/key-value-stores/GxLS8eNmlAeCnf1mK/records/SNAPSHOT"
BOARD = {"greenhouse": "https://job-boards.greenhouse.io/{}", "ashby": "https://jobs.ashbyhq.com/{}",
         "lever": "https://jobs.lever.co/{}", "lever-eu": "https://jobs.eu.lever.co/{}"}
API = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs", "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
       "lever": "https://api.lever.co/v0/postings/{}?mode=json", "lever-eu": "https://api.eu.lever.co/v0/postings/{}?mode=json"}

# Stream-parse the snapshot (it is ~100 MB+ unzipped) with the shared reader in salaries.py.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from salaries import stream_jobs
if len(sys.argv) > 1:
    src = open(sys.argv[1], encoding="utf-8")
else:
    raw = urllib.request.urlopen(urllib.request.Request(SNAPSHOT, headers={"User-Agent": "ats-job-boards-dataset"}), timeout=300).read()
    src = io.StringIO((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8")); del raw
snap = {"jobs": stream_jobs(src)}

boards = defaultdict(lambda: {"name": "", "jobs": 0, "remote": 0, "pay": 0, "depts": Counter()})
for j in snap["jobs"]:
    b = boards[(j["ats"], j["company"])]
    b["name"] = b["name"] or (j.get("companyName") or "")
    b["jobs"] += 1
    locs = " ".join(j.get("locations") or []).lower()
    b["remote"] += 1 if (j.get("workplaceType") or "").lower() == "remote" or "remote" in locs else 0
    b["pay"] += 1 if (j.get("salaryMin") or j.get("salaryMax")) else 0
    if j.get("department"):
        b["depts"][j["department"]] += 1

# Ashby's posting API has no company name; names/ashby.json maps slug -> the public board page <title>
# (jobs.ashbyhq.com/<slug>, allowed by robots.txt), refreshed occasionally by scripts/ashby_names.py.
names_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "names", "ashby.json")
ashby_names = json.load(open(names_path, encoding="utf-8")) if os.path.exists(names_path) else {}
for (ats, slug), b in boards.items():
    if not b["name"] and ats == "ashby":
        b["name"] = ashby_names.get(slug, "")

rows = sorted(boards.items(), key=lambda kv: (-kv[1]["jobs"], kv[0]))
with open("boards.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["ats", "slug", "company_name", "open_jobs", "remote_jobs", "jobs_with_pay_range", "top_department", "board_url", "api_url"])
    for (ats, slug), b in rows:
        top = b["depts"].most_common(1)[0][0] if b["depts"] else ""
        w.writerow([ats, slug, b["name"], b["jobs"], b["remote"], b["pay"], top, BOARD[ats].format(slug), API[ats].format(slug)])

per_ats = Counter(a for (a, _) in boards)
stats = {
    "generatedAt": getattr(stream_jobs, "generated_at", ""),
    "boardsWithOpenJobs": len(boards),
    "boardsByAts": dict(per_ats),
    "openJobs": sum(b["jobs"] for b in boards.values()),
    "jobsWithPayRange": sum(b["pay"] for b in boards.values()),
    "remoteJobs": sum(b["remote"] for b in boards.values()),
}
json.dump(stats, open("stats.json", "w"), indent=2)
print(json.dumps(stats))
