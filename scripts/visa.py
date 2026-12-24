#!/usr/bin/env python3
"""Visa sponsorship statements in public job posts, per board. Writes visa_sponsorship.csv.

For every Greenhouse, Ashby and Lever board in boards.csv, fetch the open jobs (with descriptions) from the
public job-board API and look for explicit sponsorship statements ("we can sponsor your visa",
"we are unable to provide visa sponsorship"). Most jobs say nothing either way; those count as unstated.
The rules mirror inferVisaSponsorship() in the ATS Jobs Feed Actor.
Usage: python scripts/visa.py [--limit N]"""
import csv, html, json, re, sys, time, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "ats-job-boards-dataset (+https://github.com/dougal-paw/ats-job-boards)"}
API = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
       "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
       "lever": "https://api.lever.co/v0/postings/{}?mode=json",
       "lever-eu": "https://api.eu.lever.co/v0/postings/{}?mode=json"}

I = re.I
VISA_NO = [re.compile(p, I) for p in [
    r"\b(unable|not able|cannot|can ?not|can't|will not|won't|do not|don't|does not|doesn't|are not|is not|aren't|isn't|not in a position|no longer|not currently)\b[^.;\n]{0,50}\b((visa|immigration|employment|work|h-?1b|employer)\s+sponsorship|sponsor\s+(visas?|h-?1b|work|employment|immigration|you|candidates|applicants|individuals))\b",
    r"\bwithout\s+(the\s+need\s+for\s+|requiring\s+|needing\s+)?(current\s+or\s+future\s+)?(employer[- ]|company[- ]|visa\s+|immigration\s+)?sponsorship\b(?!\s+for\s+(an?\s+)?(export|license|licence))",
    r"\b(visa|immigration|employment|work|permit|h-?1b)\s+sponsorship\b[^.;\n]{0,40}\b(not\s+(be\s+)?(available|offered|provided|possible)|unavailable)\b",
    r"\bsponsorship\s*(available|offered|provided)?\s*[:?]\s*no\b",
    r"\bno\s+(visa|immigration|h-?1b)\s+sponsorship\b",
    r"\b(visa|h-?1b|immigration)\s+sponsorship\s+(is\s+)?not\b",
]]
VISA_YES = [re.compile(p, I) for p in [
    r"\b(visa|immigration|h-?1b|work\s+permit)\s+sponsorship\b(?:(?!\b(not|whether|if)\b)[^.;\n]){0,40}\b(is\s+|are\s+)?(available|offered|provided|possible|supported)\b(?!\s*[:?]\s*no\b)",
    r"\b(we|will|can|able to|happy to|do|does|is able to|are able to)\s+(offer|provide|support|sponsor)\s+(full\s+)?(visas?|immigration|h-?1b|work\s+permits?)(\s+sponsorship)?\b(?!\s+transfers?)",
    r"\bsponsor\s+(your\s+|a\s+|the\s+)?(visas?|work\s+permits?|h-?1b|work\s+visas?)\b",
    r"\b(open\s+to|offers?|offering)\s+(visa|immigration)\s+sponsorship\b",
    r"\b(relocation|relocate|moving)\b[^.;\n]{0,80}\b(including|includes)\s+(visa|immigration)\s+sponsorship\b",
]]
NEG = re.compile(r"\b(not|no|unable|cannot|can't|won't|don't|doesn't|aren't|isn't|never|without|whether)\b[^.;\n!?]*$", I)

def sentence(text, m):
    a = max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1
    ends = [i for i in (text.find(c, m.end()) for c in ".!?\n") if i != -1]
    s = re.sub(r"\s+", " ", text[a:(min(ends) + 1 if ends else len(text))]).strip(" -•*✅📍")
    return s[:200]

def classify(text):
    """Return ('offered'|'not-offered'|None, evidence sentence)."""
    if not text or not re.search("sponsor", text, I):
        return None, ""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    no = next((m for r in VISA_NO for m in [r.search(text)] if m), None)
    yes = next((m for r in VISA_YES for m in r.finditer(text) if not NEG.search(text[max(0, m.start() - 50):m.start()]) and not QUESTION.match(text, m.end())), None)
    if no and not yes: return "not-offered", sentence(text, no)
    if yes and not no: return "offered", sentence(text, yes)
    return None, ""

QUESTION = re.compile(r"[^.!?\n]*\?")
# Country of an offering job, from the ATS location fields (a job can list several).
COUNTRIES = [
    ("United States", r"\b(united states|usa|u\.s\.a?\.?|us|new york|nyc|san francisco|bay area|seattle|austin|boston|los angeles|chicago|denver|palo alto|mountain view|menlo park|redwood city|san jose|sunnyvale|san mateo|oakland|berkeley|south san francisco|atlanta|miami|washington,? d\.?c\.?|philadelphia|pittsburgh|houston|dallas|san diego|salt lake city|portland|minneapolis|detroit|raleigh|nashville|phoenix|cambridge, ma|el segundo|hawthorne|irvine|brooklyn)\b"),
    ("US state", r", ?(al|ak|az|ar|ca|co|ct|de|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy)\b"),
    ("United Kingdom", r"\b(united kingdom|uk|england|scotland|wales|great britain|london|manchester|edinburgh|bristol|belfast|leeds|glasgow|birmingham|oxford|cambridge, uk|cambridge, england)\b"),
    ("Canada", r"\b(canada|toronto|vancouver|montr[eé]al|ottawa|calgary|waterloo|ontario|british columbia|quebec)\b"),
    ("Germany", r"\b(germany|deutschland|berlin|munich|m[uü]nchen|hamburg|frankfurt|cologne|k[oö]ln|stuttgart|dusseldorf|d[uü]sseldorf)\b"),
    ("Netherlands", r"\b(netherlands|holland|amsterdam|rotterdam|utrecht|the hague|eindhoven|delft)\b"),
    ("Ireland", r"\b(ireland|dublin|cork|galway)\b"),
    ("France", r"\b(france|paris|lyon|toulouse|marseille)\b"),
    ("Spain", r"\b(spain|madrid|barcelona|valencia|m[aá]laga)\b"),
    ("Switzerland", r"\b(switzerland|z[uü]rich|geneva|gen[eè]ve|lausanne|basel|zug)\b"),
    ("Sweden", r"\b(sweden|stockholm|gothenburg|malm[oö])\b"),
    ("Denmark", r"\b(denmark|copenhagen)\b"),
    ("Portugal", r"\b(portugal|lisbon|porto)\b"),
    ("Poland", r"\b(poland|warsaw|krak[oó]w|wroc[lł]aw)\b"),
    ("Australia", r"\b(australia|sydney|melbourne|brisbane|perth|canberra|adelaide)\b"),
    ("New Zealand", r"\b(new zealand|auckland|wellington|christchurch|hamilton, nz)\b"),
    ("Singapore", r"\bsingapore\b"),
    ("United Arab Emirates", r"\b(united arab emirates|uae|dubai|abu dhabi)\b"),
    ("Japan", r"\b(japan|tokyo|osaka)\b"),
    ("India", r"\b(india|bangalore|bengaluru|mumbai|hyderabad|pune|chennai|gurgaon|gurugram|new delhi|noida)\b"),
]
COUNTRIES = [(n, re.compile(p, I)) for n, p in COUNTRIES]
ISO = {"US": "United States", "GB": "United Kingdom", "UK": "United Kingdom", "CA": "Canada", "DE": "Germany", "NL": "Netherlands",
       "IE": "Ireland", "FR": "France", "ES": "Spain", "CH": "Switzerland", "SE": "Sweden", "DK": "Denmark", "PT": "Portugal",
       "PL": "Poland", "AU": "Australia", "NZ": "New Zealand", "SG": "Singapore", "AE": "United Arab Emirates", "JP": "Japan", "IN": "India"}
# "candidates from Australia", "citizens of India": nationality, not where the job is
ORIGIN = re.compile(r"\b(?:candidates?|applicants?|citizens?|nationals?|people|talent|residents?)\s+(?:from|of)\s+[A-Z][\w ,.&-]*?(?:\s+(?:or|and)\s+[A-Z][\w.&-]*(?:\s+[A-Z][\w.&-]*)*)?(?=[.;:,)!?]|$)")

def countries(locs, states=True):
    out = set()
    for l in locs:
        if not l: continue
        l = str(l)
        if l.upper() in ISO: out.add(ISO[l.upper()]); continue
        found = {n for n, r in COUNTRIES if r.search(l) and (states or n != "US state")}
        if found - {"US state"}: found.discard("US state")  # "Berlin, DE" is Germany, not Delaware
        out.update("United States" if n == "US state" else n for n in found)
    return out

TAG = re.compile(r"<[^>]+>")
def strip(h): return re.sub(r"[ \t]+", " ", html.unescape(TAG.sub("\n", html.unescape(h or ""))))

def texts(ats, data):
    """[(description text, [location strings])] per job."""
    if ats == "greenhouse":
        return [(strip(j.get("content")), [(j.get("location") or {}).get("name")] + [o.get("location") or o.get("name") for o in j.get("offices") or []])
                for j in data.get("jobs", [])]
    if ats == "ashby":
        return [(j.get("descriptionPlain") or strip(j.get("descriptionHtml")),
                 [j.get("location"), ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry")] + [x.get("location") for x in j.get("secondaryLocations") or []])
                for j in data.get("jobs", []) if j.get("isListed", True)]
    return [(" \n".join([j.get("descriptionPlain") or "", j.get("additionalPlain") or ""] + [strip(l.get("content")) for l in j.get("lists") or []]),
             [(j.get("categories") or {}).get("location"), j.get("country")] + list((j.get("categories") or {}).get("allLocations") or []))
            for j in data]

def fetch(row):
    ats, slug = row["ats"], row["slug"]
    for attempt in range(3):
        try:
            if ats.startswith("lever"): time.sleep(1)  # Lever: about one request per second overall
            with urllib.request.urlopen(urllib.request.Request(API[ats].format(slug), headers=UA), timeout=60) as r:
                data = json.loads(r.read())
            break
        except Exception as e:
            if getattr(e, "code", None) == 404: return row, None
            time.sleep(2 + 3 * attempt)
    else:
        return row, None
    ts = texts(ats, data)
    res = Counter(); ev = {"offered": Counter(), "not-offered": Counter()}; byc = Counter(); evc = {}
    for t, locs in ts:
        v, s = classify(t)
        res[v] += 1
        if v: ev[v][s] += 1
        if v == "offered":
            said = countries([ORIGIN.sub(" ", s)], states=False)  # "we can sponsor visas to Germany" limits the offer
            cs = said or countries(locs)
            if not said and len(cs) > 3: cs = set()  # multi-country remote post with no country named: ambiguous
            for c in cs:
                byc[c] += 1; evc.setdefault(c, Counter())[s] += 1
    return row, {"jobs": len(ts), "offered": res["offered"], "not": res["not-offered"],
                 "ev_yes": ev["offered"].most_common(1)[0][0] if ev["offered"] else "",
                 "ev_no": ev["not-offered"].most_common(1)[0][0] if ev["not-offered"] else "",
                 "byc": {c: (n, evc[c].most_common(1)[0][0]) for c, n in byc.items()}}

def main():
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    rows = [r for r in csv.DictReader(open("boards.csv", encoding="utf-8")) if r["ats"] in API]
    rows = rows[:limit] if limit else rows
    gh = [r for r in rows if not r["ats"].startswith("lever")]
    lv = [r for r in rows if r["ats"].startswith("lever")]
    out = []
    with ThreadPoolExecutor(6) as ex:
        out += list(ex.map(fetch, gh))
    with ThreadPoolExecutor(1) as ex:
        out += list(ex.map(fetch, lv))
    fields = ["ats", "slug", "company_name", "open_jobs", "jobs_offering_sponsorship", "jobs_ruling_out_sponsorship",
              "example_offering", "example_ruling_out", "board_url"]
    w = csv.writer(open("visa_sponsorship.csv", "w", newline="", encoding="utf-8"))
    w.writerow(fields)
    tot = Counter()
    for row, r in sorted(out, key=lambda x: (-(x[1] or {}).get("offered", 0), -(x[1] or {}).get("not", 0), x[0]["slug"])):
        if not r or not r["jobs"]: continue
        tot["boards"] += 1; tot["jobs"] += r["jobs"]; tot["offered"] += r["offered"]; tot["not"] += r["not"]
        tot["b_off"] += r["offered"] > 0; tot["b_not"] += r["not"] > 0
        if not (r["offered"] or r["not"]): continue
        w.writerow([row["ats"], row["slug"], row["company_name"], r["jobs"], r["offered"], r["not"], r["ev_yes"], r["ev_no"], row["board_url"]])
    cw = csv.writer(open("visa_by_country.csv", "w", newline="", encoding="utf-8"))
    cw.writerow(["country", "ats", "slug", "company_name", "jobs_offering_sponsorship_in_country", "example_offering", "board_url"])
    crow = [(c, row, n, e) for row, r in out if r for c, (n, e) in r["byc"].items()]
    for c, row, n, e in sorted(crow, key=lambda x: (x[0], -x[2], x[1]["slug"])):
        cw.writerow([c, row["ats"], row["slug"], row["company_name"], n, e, row["board_url"]])
    json.dump({"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "boardsScanned": tot["boards"], "jobsScanned": tot["jobs"],
               "jobsOffering": tot["offered"], "jobsRulingOut": tot["not"], "boardsOffering": tot["b_off"], "boardsRulingOut": tot["b_not"]},
              open("visa_stats.json", "w"), indent=1)
    print(dict(tot))

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        for t, v in [("We can sponsor your visa.", "offered"), ("Visa sponsorship is available for Germany only.", "offered"),
                     ("Please note we are unable to provide relocation or visa sponsorship for this position.", "not-offered"),
                     ("Must work without employer sponsorship now or in the future.", "not-offered"),
                     ("Comply with export laws without sponsorship for an export license.", None), ("Act as executive sponsor for key deals.", None),
                     ("An active clearance is not required, and we will sponsor the clearance process.", None),
                     ("We do sponsor visas! However, we are not able to sponsor visas for every role.", None),
                     ("We are not currently able to sponsor visas for fellows.", "not-offered"), ("", None),
                     ("Visa Sponsorship Available: No", "not-offered"), ("Each posting states whether visa sponsorship for employment is available for that role.", None),
                     ("Visa/work permit sponsorship is not available.", "not-offered"), ("At the moment, this role isn\u2019t open to visa sponsorship applications.", "not-offered"),
                     ("We can\u2019t offer visa sponsorship for this role.", "not-offered"), ("Can you sponsor visas?", None),
                     ("Working knowledge of work authorization, including visa sponsorship and renewals.", None),
                     ("Relocation support, including visa sponsorship and allowance.", "offered"),
                     ("You are allowed to work in the US without needing us to sponsor a visa.", None),
                     ("Authorized to work in the US; we support visa transfers only, not new sponsorships", None),
                     ("Visa sponsorship available if needed.", "offered"), ("If you are exceptional, we will sponsor your visa.", "offered"), ("We sponsor H1B, O1, EB1, L1, STEM OPT, and more.", "offered")]:
            assert classify(t)[0] == v, (t, classify(t))
        assert countries([ORIGIN.sub(" ", "We sponsor visas for candidates from Australia or New Zealand.")], states=False) == set()
        assert countries([ORIGIN.sub(" ", "We can sponsor visas to Germany for candidates from India.")], states=False) == {"Germany"}
        assert countries(["London, UK"]) == {"United Kingdom"}, countries(["London, UK"])
        assert countries(["San Francisco, CA", "Remote"]) == {"United States"}
        assert countries(["Berlin", "DE"]) == {"Germany"} and countries(["Remote"]) == set() and countries(["Toronto, ON"]) == {"Canada"}
        assert countries(["Berlin, DE"]) == {"Germany"} and countries(["Bengaluru, IN"]) == {"India"} and countries(["Austin, TX"]) == {"United States"}
        assert countries(["Cambridge, MA"]) == {"United States"} and countries(["Sydney, Australia"]) == {"Australia"}
        print("selftest ok", classify("Hi. ✅ We can sponsor visas for the UK (not Spain). Bye"))
    else:
        main()
