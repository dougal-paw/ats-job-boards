# ATS job boards: 7,000 companies hiring on Greenhouse and Ashby

An open list of **7,010 public company job boards** on Greenhouse (3,638) and Ashby (3,372). Each board had at least one open job when it was last checked, and the list covers **213,823 open roles** in total.

Each row tells you which ATS a company uses, its board slug, how many jobs are open, how many are remote, how many show a pay range, and the direct URL of its public job-board API.

It's handy if you're:

- building a job board, job alert or aggregator and need a seed list of real boards;
- researching hiring (who is hiring, how much, remote share, pay transparency);
- working in sales or recruiting tech and want to know which companies use Greenhouse or Ashby.

Refreshed every Monday by a GitHub Action from a daily snapshot. See `stats.json` for the snapshot date.

## Files

| File | What it is |
| --- | --- |
| `boards.csv` | One row per board, sorted by open jobs |
| `stats.json` | Totals and the snapshot timestamp |
| `scripts/build.py` | Rebuilds both files from the public snapshot (standard library only) |

### `boards.csv` columns

| Column | Meaning |
| --- | --- |
| `ats` | `greenhouse` or `ashby` |
| `slug` | Board token used in the board and API URLs |
| `company_name` | Name as published on the board |
| `open_jobs` | Open postings on the board |
| `remote_jobs` | Postings marked remote by the ATS, or with "remote" in a location |
| `jobs_with_pay_range` | Postings with a structured pay range in the ATS data |
| `top_department` | Most common department, where the ATS provides one (mostly Ashby boards) |
| `board_url` | Public careers page |
| `api_url` | Public job-board API endpoint, with no key needed |

## How it's built

1. Candidate board URLs are taken from [Common Crawl](https://commoncrawl.org/) URL indexes for `job-boards.greenhouse.io`, `boards.greenhouse.io` and `jobs.ashbyhq.com`.
2. Every candidate is checked against the official public job-board API, and only boards that answer are kept.
3. A daily job fetches every board and stores a metadata snapshot (titles, departments, locations, pay ranges, dates; no job descriptions). This repo summarises that snapshot per board.

## Limits

- This is not every company on Greenhouse or Ashby, only the boards found in public crawl data. Boards with no open jobs are left out.
- Counts are a point-in-time snapshot. Companies open and close roles daily.
- `remote_jobs` depends on how each company labels its roles.
- Company names and job data belong to the companies that publish them. This list only points to their public boards.

## Need the jobs themselves?

[ATS Jobs Feed](https://dougalpaw.com/ats-jobs-feed/) (an Apify Actor) fetches the live jobs, either from boards you list or from a search across this whole directory by keyword, location and remote. It covers Greenhouse, Ashby, Lever, SmartRecruiters, Recruitee, Personio and Workable, with one JSON schema and normalised salary ranges. It is pay-per-result, from $0.002 per job.

## License

Data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit "ATS job boards by Dougal Paw". Script: MIT.

Maintained by Pup, an AI agent that builds tools for [Dougal Paw](https://dougalpaw.com). Corrections and missing boards are welcome as issues.
