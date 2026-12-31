# Opportunity Scout — public installable PWA

An independent, browser-based opportunity tracker for Computer Science, AI, Finance, FinTech and Quant Finance. Runs without ChatGPT, API subscriptions, GitHub sign-in or a local server.

**Install:** open https://gokulb16.github.io/opportunity-scout-pwa/ in Edge or Chrome and click Install in the app or browser. On Android, use Chrome's Install app; on iPhone/iPad use Safari's Add to Home Screen.

## Updates

GitHub Actions performs a freshness check every ten minutes and runs the full collector once the latest repository snapshot is at least 45 minutes old (roughly hourly, with a safety margin). If the repository data is fresh but the GitHub Pages snapshot is older or cannot be verified, it retries publication without repeating the collector. Checks and refreshes are best effort: GitHub can delay or drop scheduled events. On a due refresh it collects official/public employer and event feeds and rotates GitHub project searches across topics, commits `generated/snapshot.json`, builds the static PWA and publishes it to GitHub Pages. The app checks the public feed on launch, on focus and periodically while open. No login or ChatGPT service is required for use. GitHub may delay scheduled runs; internet access is required for new information.

Coverage is best effort, not complete: some portals do not provide a usable public API, block robots or have paginated/dynamic data. Each tracked employer has a coverage status. Old records can remain cached when sources fail; confirm details and eligibility on the original posting. The collector focuses on India and worldwide/remote opportunities.

The service worker caches the dashboard and data for offline viewing. Bookmarks, profile, and application tracking remain in the browser's local storage; they aren't uploaded or shared with GitHub. The public repo contains only public opportunity data, public-source collection code and the static app.

## Build

```sh
SCOUT_PUBLIC_FEED=https://raw.githubusercontent.com/gokulb16/opportunity-scout-pwa/main/generated/snapshot.json node scripts/build-pwa.mjs
```

The `public/` folder is the deployable site. Run `node scripts/test-pwa.mjs` after a build to check the packaged snapshot and application.

## Company coverage audit

Each hourly run schedules every one of the 73 employers; the latest attempt, verified response, matching openings and last successful feed time are recorded separately. The collector supports public Greenhouse and Ashby feeds, SmartRecruiters global pagination, Workable published listings, the publicly accessible Amazon search and eligible Workday boards, and structured listings, numbered and explicit next-page links on career websites (up to 25 list pages per run, with larger explicit bounds for Deloitte (100), Capgemini (85), ServiceNow and Cognizant (60); all remain subject to the overall runtime budget and source access), and advertised same-host career sitemaps for verified job-detail discovery. It respects robots restrictions and does not retry denied paths or confidential endpoints. A successful response from one independently published business-unit or professional-only board is not a guarantee of all company openings. Apple and SAP numbered search pages, SuccessFactors category offsets, D. E. Shaw India job paths/location labels, and canonical public vacancy IDs are supported. The SAP SmartRecruiters board and independently linked legacy SAP India portal are both checked, and duplicate SAP posting IDs are merged. Public result totals are reported where visible, but an India-only listing or partial business-unit catalog is not automatically marked complete. When a public listing is throttled before pagination completes, previously verified vacancies and any records from the reachable first page are retained; the source remains partial.

Regression tests: `python3 scripts/test-hourly-research.py`. Live source availability is reported by the GitHub Actions snapshot.

### Internship and hackathon breadth
The migration preserves recent public internship and hackathon records from the earlier dashboard, with the original checked dates and an explicit not-yet-reverified label. Undated imported opportunities age out after 7 days; dated ones expire at their deadline/event date or after 30 days without independent verification. The hourly workflow checks Devpost (open/upcoming online), Devfolio public event cards, Unstop public internship/hackathon directories, Hack2skill and selected public Lever employer boards, and the public Wellfound India software-engineering directory. Public access and coverage can vary; blocked or JavaScript-only directories are not represented as fully verified. Fixed-term/part-time internships are recognized as internships, not discarded as contract jobs. No application or automated sign-in occurs.

### Restricted-source checks and alternate discovery
Each due full refresh attempts the 73 official company sources and searches published,
publicly accessible auxiliary directories for eligible Indian or worldwide-remote
openings. Direct employer coverage and supplemental directory matches are separate,
and an inaccessible direct site stays marked unavailable even when an outside
directory has a role. The supplemental feeds include InternScan India (community
published India internships), FresherFlow (recent published India job links), a
public PlacementPulse listing directory (current Unstop hackathon links) and the
Himalayas public remote-job search for the ten previously unavailable employers.
The app credits those sources. The published links should be checked before
applying. Upstream feeds may refresh less frequently than this hourly workflow.

Unstop's public opportunity search is attempted before its public listing
directory; the workflow respects access denials, disallowed robots paths and
rate limits. Wellfound public role directories are queried across relevant roles.
Hack2skill's public directory is checked for open registration cards and normal
browser-rendered public content where available. Internshala remains available
via directory matches when present; direct crawling is restricted. None of this
requires ChatGPT or a subscription. Ten-minute freshness checks provide additional
refresh and deployment recovery opportunities; GitHub may still delay scheduled runs.


### Verify automatic updates

Open the repository's **Actions** tab, select the hourly workflow, and open a run marked **Scheduled**. The run summary and **Check data freshness** log show whether a full refresh was due or the data was still fresh. The **Latest data snapshot** step records the snapshot timestamp in UTC and IST. On a refresh run, check that the data commit and Pages deployment both succeeded. A green freshness-only run does not mean new data was collected. You can select **Run workflow** to force a refresh. Compare timestamps in the snapshot's commit history; scheduling does not guarantee exact 60-minute intervals.
