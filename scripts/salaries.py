#!/usr/bin/env python3
"""Posted annual salary ranges by role family and region, from the public daily snapshot
of Greenhouse, Ashby and Lever job boards. Writes salary_ranges.csv, salary_ranges.json and
remote_vs_onsite.csv (US only: remote vs on-site/hybrid in the big tech hubs vs elsewhere).
Usage: python scripts/salaries.py [local_snapshot.json]  (downloads the snapshot if no path given)"""
import csv, gzip, io, json, re, statistics, sys, urllib.request
from collections import defaultdict

SNAPSHOT = "https://api.apify.com/v2/key-value-stores/GxLS8eNmlAeCnf1mK/records/SNAPSHOT"
MIN_N = 30  # minimum annual ranges per cell to publish

def stream_jobs(f):
    """Yield job objects one at a time from the snapshot JSON (keeps memory low)."""
    dec = json.JSONDecoder(); buf = f.read(1 << 20); i = buf.index('"jobs":[') + 8
    gen = re.search(r'"generatedAt":"([^"]+)"', buf); stream_jobs.generated_at = gen.group(1) if gen else ""
    while True:
        while True:
            while i < len(buf) and buf[i] in ", \n\r\t": i += 1
            if i < len(buf) and buf[i] == "]": return
            try:
                o, i = dec.raw_decode(buf, i); break
            except (json.JSONDecodeError, IndexError):
                more = f.read(1 << 20)
                if not more: return
                buf = buf[i:] + more; i = 0
        yield o
        if i > (1 << 20): buf = buf[i:]; i = 0

# Role families, matched on the lower-cased title in order (first match wins).
ROLES = [
    ("Engineering manager", r"\b(engineering manager|manager,? (software )?engineering|director,? engineering|engineering director|head of engineering|vp,? engineering)\b"),
    ("Machine learning / AI engineer", r"\b(machine learning|ml engineer|mle\b|ai engineer|applied scientist|research engineer|deep learning|llm)\b"),
    ("Data scientist", r"\bdata scien"),
    ("Data engineer", r"\b(data engineer|analytics engineer|data platform)\b"),
    ("Data / business analyst", r"\b(data analyst|business analyst|business intelligence|bi analyst|analytics manager|product analyst)\b"),
    ("Security engineer", r"\b(security engineer|security analyst|appsec|application security|detection|offensive security|security architect)\b"),
    ("DevOps / SRE / infrastructure", r"\b(devops|site reliability|sre\b|infrastructure engineer|platform engineer|cloud engineer|production engineer)\b"),
    ("Mobile engineer", r"\b(ios|android|mobile) (software )?(engineer|developer)\b"),
    ("Frontend engineer", r"\b(front[- ]?end|frontend|ui engineer|web developer)\b"),
    ("Backend engineer", r"\b(back[- ]?end|backend)\b"),
    ("Hardware / embedded engineer", r"\b(hardware|embedded|firmware|electrical engineer|asic|fpga|rf engineer)\b"),
    ("Software engineer", r"\b(software engineer|software developer|full[- ]?stack|fullstack|member of technical staff|swe\b|developer\b|programmer)\b"),
    ("Product designer", r"\b(product designer|ux designer|ui/ux|ux/ui|design lead|user experience designer)\b"),
    ("Product manager", r"\b(product manager|product owner|head of product|director,? product|product lead|group product manager|technical program manager|program manager)\b"),
    ("Solutions / sales engineer", r"\b(solutions? engineer|sales engineer|solutions? architect|forward deployed|pre-?sales)\b"),
    ("Account executive", r"\b(account executive|\bae\b)"),
    ("Sales development (SDR/BDR)", r"\b(sales development|business development rep|sdr\b|bdr\b)\b"),
    ("Account / customer success manager", r"\b(account manager|customer success|client success|customer success manager|csm\b)\b"),
    ("Customer support", r"\b(support specialist|support engineer|customer support|technical support|support agent|customer service|customer experience)\b"),
    ("Marketing", r"\b(marketing|growth|demand gen|brand|content|seo\b|communications|pr manager)\b"),
    ("Recruiter / talent", r"\b(recruit|talent acquisition|sourcer|people partner|hr business partner|hrbp|people operations)\b"),
    ("Finance / accounting", r"\b(account(ant|ing)|controller|finance|financial|fp&a|tax\b|payroll|treasury)\b"),
    ("Legal / compliance", r"\b(counsel|attorney|legal|paralegal|compliance)\b"),
    ("Operations", r"\b(operations|ops manager|bizops|business operations|strategy & operations|chief of staff)\b"),
]
ROLES = [(n, re.compile(p)) for n, p in ROLES]

SENIORITY = [
    ("Intern", re.compile(r"\bintern(ship)?\b")),
    ("Principal / distinguished", re.compile(r"\b(principal|distinguished|fellow)\b")),
    ("Staff", re.compile(r"\bstaff\b")),
    ("Lead", re.compile(r"\b(lead|tech lead)\b")),
    ("Senior", re.compile(r"\b(senior|sr\.?|iii|level 3|l5)\b")),
    ("Junior / entry", re.compile(r"\b(junior|jr\.?|entry|new grad|graduate|associate|i\b)")),
]

US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
UK = re.compile(r"\b(united kingdom|uk|england|scotland|wales|london|manchester|edinburgh|bristol|cambridge, uk|belfast|leeds|glasgow)\b")
CA = re.compile(r"\b(canada|toronto|vancouver|montreal|ottawa|calgary|ontario|british columbia|quebec)\b")
US = re.compile(r"\b(united states|usa|u\.s\.|us\b|new york|san francisco|seattle|austin|boston|los angeles|chicago|denver|nyc|bay area|remote - us|remote, us)")
EU = re.compile(r"\b(germany|berlin|munich|france|paris|netherlands|amsterdam|spain|madrid|barcelona|ireland|dublin|italy|milan|portugal|lisbon|poland|warsaw|sweden|stockholm|denmark|copenhagen|belgium|brussels|austria|vienna|finland|helsinki|czech|prague|europe|emea)\b")

def region(job):
    cur = job.get("salaryCurrency"); locs = " ".join(job.get("locations") or [])
    low = locs.lower()
    if cur == "USD":
        if CA.search(low) or UK.search(low) or EU.search(low): return None
        if US.search(low) or any(re.search(r",\s*%s\b" % s, locs) for s in US_STATES) or "remote" in low:
            return "United States"
        return None
    if cur == "GBP" and UK.search(low): return "United Kingdom"
    if cur == "CAD" and CA.search(low): return "Canada"
    if cur == "EUR" and EU.search(low): return "Eurozone / EU"
    return None

CURRENCY = {"United States": "USD", "United Kingdom": "GBP", "Canada": "CAD", "Eurozone / EU": "EUR"}

def role_of(title):
    t = title.lower()
    for name, rx in ROLES:
        if rx.search(t): return name
    return None

def seniority_of(title):
    t = title.lower()
    for name, rx in SENIORITY:
        if rx.search(t): return name
    return "Mid / unspecified"

def q(vals, p):
    vals = sorted(vals); k = (len(vals) - 1) * p; f = int(k); c = min(f + 1, len(vals) - 1)
    return vals[f] + (vals[c] - vals[f]) * (k - f)

HUB = re.compile(r"san francisco|\bsf\b|bay area|palo alto|mountain view|menlo park|san jose|sunnyvale|redwood city|oakland|new york|\bnyc\b|brooklyn|seattle|bellevue|redmond", re.I)
WORKPLACES = ["Remote", "On-site/hybrid: SF Bay Area, New York, Seattle", "On-site/hybrid: elsewhere in the US"]

def workplace_of(job):
    """US jobs only. None when the ATS gives no workplace type (those are left out of the split)."""
    w = job.get("workplaceType")
    if w == "remote": return WORKPLACES[0]
    if w in ("onsite", "hybrid"): return WORKPLACES[1] if HUB.search(" | ".join(job.get("locations") or [])) else WORKPLACES[2]
    return None

def summarise(cells, names=("role", "region", "seniority")):
    out = []
    for key, rs in cells.items():
        if len(rs) < MIN_N: continue
        mids = [(a + b) / 2 for a, b in rs]
        out.append(dict(zip(names, key)) | {
            "currency": CURRENCY[key[1]], "n": len(rs),
            "p25_mid": int(round(q(mids, .25), -3)), "median_mid": int(round(statistics.median(mids), -3)), "p75_mid": int(round(q(mids, .75), -3)),
            "median_min": int(round(statistics.median(a for a, _ in rs), -3)), "median_max": int(round(statistics.median(b for _, b in rs), -3)),
            "median_spread_pct": round(statistics.median((b - a) / ((a + b) / 2) * 100 for a, b in rs if a + b > 0)),
        })
    return out

def main():
    if len(sys.argv) > 1:
        f = open(sys.argv[1], encoding="utf-8")
    else:
        raw = urllib.request.urlopen(urllib.request.Request(SNAPSHOT, headers={"User-Agent": "ats-job-boards-dataset"}), timeout=300).read()
        f = io.StringIO((gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8"))
    by_role, by_sen, by_wp = defaultdict(list), defaultdict(list), defaultdict(list)
    total = annual = 0
    boards = set()
    for j in stream_jobs(f):
        total += 1
        ats = (j.get("ats") or "").replace("lever-eu", "lever")
        if ats: boards.add((ats, j.get("company")))
        lo, hi = j.get("salaryMin"), j.get("salaryMax")
        if j.get("salaryInterval") != "year" or not (lo or hi): continue
        lo, hi = lo or hi, hi or lo
        if lo > hi: lo, hi = hi, lo
        reg = region(j)
        if not reg: continue
        lim = (15000, 1500000)
        if not (lim[0] <= lo and hi <= lim[1]) or hi > lo * 4: continue
        annual += 1
        r = role_of(j.get("title") or "")
        by_role[(r or "All roles", reg, "All")].append((lo, hi))
        wp = workplace_of(j) if reg == "United States" else None
        if wp:
            by_wp[("All roles", reg, wp)].append((lo, hi))
            if r: by_wp[(r, reg, wp)].append((lo, hi))
        if r:
            by_role[("All roles", reg, "All")].append((lo, hi))
            by_sen[(r, reg, seniority_of(j["title"]))].append((lo, hi))
    rows = summarise(by_role)
    sen = summarise(by_sen)
    order = {n: i for i, (n, _) in enumerate(ROLES)}
    rows.sort(key=lambda r: (r["region"] != "United States", r["region"], order.get(r["role"], -1)))
    sen.sort(key=lambda r: (r["region"] != "United States", r["region"], order.get(r["role"], -1), r["median_mid"]))
    wpr = summarise(by_wp, ("role", "region", "workplace"))
    wpr.sort(key=lambda r: (order.get(r["role"], -1), WORKPLACES.index(r["workplace"])))
    # Only publish roles that have all three workplace cells, so comparisons are like for like.
    full = {ro for ro in {r["role"] for r in wpr} if sum(r["role"] == ro for r in wpr) == len(WORKPLACES)}
    wpr = [r for r in wpr if r["role"] in full]
    wcols = ["role", "region", "workplace", "currency", "n", "p25_mid", "median_mid", "p75_mid", "median_min", "median_max", "median_spread_pct"]
    with open("remote_vs_onsite.csv", "w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=wcols); w.writeheader(); w.writerows(wpr)
    cols = ["role", "region", "seniority", "currency", "n", "p25_mid", "median_mid", "p75_mid", "median_min", "median_max", "median_spread_pct"]
    with open("salary_ranges.csv", "w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=cols); w.writeheader(); w.writerows(rows + sen)
    meta = {"generatedAt": getattr(stream_jobs, "generated_at", ""), "jobsInSnapshot": total, "annualRangesUsed": annual, "minRangesPerCell": MIN_N,
            "boards": len(boards), "sources": sorted({a for a, _ in boards})}
    json.dump({"meta": meta, "byRole": rows, "byRoleAndSeniority": sen, "byWorkplaceUS": wpr}, open("salary_ranges.json", "w"), indent=1)
    print(json.dumps(meta))

if __name__ == "__main__":
    main()
