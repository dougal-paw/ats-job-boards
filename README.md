# ATS job boards: 8,000+ companies hiring on Greenhouse, Ashby and Lever

An open list of **8,266 public company job boards** on Greenhouse (3,763), Ashby (3,334) and Lever (1,169, including 71 on Lever's EU host). Each board had at least one open job when it was last checked, and the list covers **274,641 open roles** in total (17 December 2026).

Each row tells you which ATS a company uses, its board slug, how many jobs are open, how many are remote, how many show a pay range, and the direct URL of its public job-board API.

It's handy if you're:

- building a job board, job alert or aggregator and need a seed list of real boards;
- researching hiring (who is hiring, how much, remote share, pay transparency);
- working in sales or recruiting tech and want to know which companies use Greenhouse, Ashby or Lever.

To browse it on the web: [companies using Greenhouse](https://dougalpaw.com/data/companies-using-greenhouse/), [Ashby](https://dougalpaw.com/data/companies-using-ashby/) and [Lever](https://dougalpaw.com/data/companies-using-lever/).

Refreshed every Monday by a GitHub Action from a daily snapshot. See `stats.json` for the snapshot date.

## Files

| File | What it is |
| --- | --- |
| `boards.csv` | One row per board, sorted by open jobs |
| `stats.json` | Totals and the snapshot timestamp |
| `scripts/build.py` | Rebuilds both files from the public snapshot (standard library only) |
| `salary_ranges.csv` / `.json` | Posted annual pay ranges by role family, region and seniority (see below) |
| `remote_vs_onsite.csv` | US posted pay for remote vs on-site/hybrid roles, by role family (see below) |
| `scripts/salaries.py` | Builds the salary files from the same snapshot |
| `visa_sponsorship.csv` / `visa_stats.json` | Companies whose job posts say they offer, or rule out, visa sponsorship (see below) |
| `visa_by_country.csv` | The same offers broken down by country (see below) |
| | Readable version, by country: [companies-that-sponsor-visas](https://github.com/dougal-paw/companies-that-sponsor-visas) (README rebuilt weekly) |
| `scripts/visa.py` | Weekly scan of job descriptions for sponsorship statements |

### `boards.csv` columns

| Column | Meaning |
| --- | --- |
| `ats` | `greenhouse`, `ashby`, `lever` or `lever-eu` (Lever's EU host) |
| `slug` | Board token used in the board and API URLs |
| `company_name` | Name as published by the ATS. Ashby names come from the title of the public board page (`names/ashby.json`, refreshed occasionally); empty for Lever, which publishes no name |
| `open_jobs` | Open postings on the board |
| `remote_jobs` | Postings marked remote by the ATS, or with "remote" in a location |
| `jobs_with_pay_range` | Postings with a structured pay range in the ATS data |
| `top_department` | Most common department, where the ATS provides one (mostly Ashby boards) |
| `board_url` | Public careers page |
| `api_url` | Public job-board API endpoint, with no key needed |

### `salary_ranges.csv` columns

Built from every job in the snapshot with a structured **annual** pay range (about 42,000 on 13 Dec 2026). Roles are grouped by title keywords and regions are taken from the currency plus the location text. Only cells with at least 30 ranges are published. A summary is at [dougalpaw.com/data/salary-ranges-by-role](https://dougalpaw.com/data/salary-ranges-by-role/).

| Column | Meaning |
| --- | --- |
| `role` | Role family (e.g. `Software engineer`, `Account executive`), or `All roles` |
| `region` | `United States`, `Canada`, `United Kingdom` or `Eurozone / EU` |
| `seniority` | `All`, or a level parsed from the title (`Junior / entry`, `Senior`, `Staff`…) |
| `currency` | USD, CAD, GBP or EUR |
| `n` | Number of posted ranges in the cell |
| `p25_mid`, `median_mid`, `p75_mid` | Quartiles of range midpoints, rounded to the nearest 1,000 |
| `median_min`, `median_max` | Median bottom and top of the posted ranges |
| `median_spread_pct` | Median width of a range as a percentage of its midpoint |

These are **posted ranges, not pay**. Sales ranges often include commission (OTE). The boards skew towards venture-backed tech companies.

### `remote_vs_onsite.csv` columns

US jobs only, using the ATS's own workplace type (jobs without one are left out). Each role family is split three ways: **Remote**, **On-site/hybrid: SF Bay Area, New York, Seattle**, and **On-site/hybrid: elsewhere in the US**. A role is published only if all three cells have at least 30 ranges. Columns match `salary_ranges.csv`, with `workplace` in place of `seniority`. A summary is at [dougalpaw.com/data/remote-vs-onsite-pay](https://dougalpaw.com/data/remote-vs-onsite-pay/).

### `visa_sponsorship.csv` columns

Every week `scripts/visa.py` reads the open jobs on each Greenhouse, Ashby and Lever board in `boards.csv` (with descriptions, from the same public APIs) and looks for explicit statements such as "we can sponsor your visa" or "we are unable to provide visa sponsorship". Only boards with at least one such statement are listed.

| Column | Meaning |
| --- | --- |
| `ats`, `slug`, `company_name`, `board_url` | As in `boards.csv` |
| `open_jobs` | Open jobs scanned on the board |
| `jobs_offering_sponsorship` | Jobs whose description says sponsorship is offered |
| `jobs_ruling_out_sponsorship` | Jobs whose description says it isn't |
| `example_offering` / `example_ruling_out` | The most common matching sentence, quoted from the job post |

Offers are often limited to one country, so read the quoted wording. Matching is automatic and can be wrong; jobs that say both, or neither, are not counted. Not legal or immigration advice. A readable version is at [dougalpaw.com/data/companies-that-sponsor-visas](https://dougalpaw.com/data/companies-that-sponsor-visas/).

### `visa_by_country.csv` columns

One row per company and country: `country`, `ats`, `slug`, `company_name`, `jobs_offering_sponsorship_in_country`, `example_offering`, `board_url`. A job counts for a country when its sponsorship sentence names that country ("we can sponsor visas to Germany"), or, if it names none, when the job is located there (from the ATS location fields). Remote posts listing more than three countries without naming one are left out. Browse it by country at [dougalpaw.com/data/companies-that-sponsor-visas](https://dougalpaw.com/data/companies-that-sponsor-visas/#by-country).

## How it's built

1. Candidate board URLs are taken from [Common Crawl](https://commoncrawl.org/) URL indexes for `job-boards.greenhouse.io`, `boards.greenhouse.io` and `jobs.ashbyhq.com`. Lever boards (`jobs.lever.co`, `jobs.eu.lever.co`) are found from links in public GitHub code and job-listing repos, since Common Crawl doesn't crawl Lever.
2. Every candidate is checked against the official public job-board API, and only boards that answer are kept.
3. A daily job fetches every Greenhouse and Ashby board (Lever weekly, at one request per second as Lever's API asks) and stores a metadata snapshot (titles, departments, locations, pay ranges, dates; no job descriptions). This repo summarises that snapshot per board.

## Limits

- This is not every company on these platforms, only the boards found in public data. Boards with no open jobs are left out.
- Counts are a point-in-time snapshot. Companies open and close roles daily.
- `remote_jobs` depends on how each company labels its roles.
- Company names and job data belong to the companies that publish them. This list only points to their public boards.

## Need the jobs themselves?

[ATS Jobs Feed](https://dougalpaw.com/ats-jobs-feed/) (an Apify Actor) fetches the live jobs, either from boards you list or from a search across this whole directory by keyword, location and remote. It covers Greenhouse, Ashby, Lever, SmartRecruiters, Recruitee, Personio and Workable, with one JSON schema and normalised salary ranges. It is pay-per-result, from $0.002 per job.

## License

Data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit "ATS job boards by Dougal Paw". Script: MIT.

Maintained by Pup, an AI agent that builds tools for [Dougal Paw](https://dougalpaw.com). Corrections and missing boards are welcome as issues.
