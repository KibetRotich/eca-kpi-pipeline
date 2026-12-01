"""Nightly sync of project measurement frameworks kept in Google Sheets (Sprint 31).

For every row of project_mf_sheets with source_table = 'project_mf_sheet_values',
read the linked sheet's tidy tab (normally "dashboard_input": one row per
indicator x period) and mirror it into project_mf_sheet_values for that project
(upsert + prune). The /targets project window shows it like Seedlings tab 8.

Columns read by header name (extra columns are ignored):
  indicator_id, level, indicator, unit, baseline, end_target, cumulative (Y/N),
  period_end (YYYY-MM), period, total, male, female, youth, survival_rate_%, note
  optional: target_direct, non_individual, eop_achievement, eop_male, eop_female, eop_youth,
            overall_achievement

Auth: GOOGLE_CREDENTIALS (service account, as etl.yml) + NEXT_PUBLIC_SUPABASE_URL /
SUPABASE_SERVICE_ROLE_KEY. A sheet the service account cannot open is skipped with
a warning (its last good copy stays in Supabase) and the error is stored in
project_mf_sheets.last_error — one unshared sheet never fails the others.

  python sync_framework_sheets.py                        # all linked sheets
  python sync_framework_sheets.py --project KE-P2P-001 --csv FILE   # one project from a local CSV
  python sync_framework_sheets.py --project KE-P2P-001 --county-json FILE   # county tabs from a local JSON
                                                         # ({tab: [[cell, ...], ...]}, Sprint 32)

County tabs (project_mf_sheets.county_tabs, Sprint 32) are IPTT-format tabs, one per county;
they are parsed by iptt.parse_iptt and mirrored into project_mf_sheet_county_values.

Safeguards (Sprint 51) — the sheets are editable by many people, so a damaged sheet must not wipe
a framework. Nothing is written for a project when its tab is missing a required column, returns no
rows, or would delete more than MAX_PRUNE_SHARE of the project's rows (and more than MIN_PRUNE
rows) in one run; the error is stored in project_mf_sheets.last_error and the run fails at the end
(after every other sheet is synced) so GitHub emails the owner. An intended restructure is let
through with FRAMEWORK_ALLOW_PRUNE=CODE[,CODE] (workflow_dispatch input allow_prune). End-target
changes are listed as warnings; every change is kept in project_mf_sheet_values_history.
"""
import os, sys, csv, json, datetime, time, urllib.parse
import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "save_seedlings"))
from load_supabase import _load_env, upsert, select_all, delete_where   # noqa: E402
from fetch_framework import clean_rows, num                              # noqa: E402  (same tidy-tab parser as SAVE)
sys.path.insert(0, HERE)
from iptt import parse_iptt, norm                                        # noqa: E402

EXTRA_NUM = {"target_direct": "target_direct", "non_individual": "non_individual",
             # end-of-project figure reported by the sheet (KE-CSV-001, Sprint 34): progress when years overlap
             "eop_achievement": "eop_total", "eop_male": "eop_male", "eop_female": "eop_female", "eop_youth": "eop_youth",
             # overall achievement so far reported by the sheet (UG-HAR-001, Sprint 37): progress where given
             "overall_achievement": "overall_total",
             # target planned in the period, for the Network KPIs farmers timeline (Sprint 43)
             "target_period": "target_period"}
# optional columns: a sheet without them keeps what is already in Supabase (e.g. P2P Tanzania, view-only)
KEEP_IF_ABSENT = ("network_kpi", "target_period")
# Option A layout: the four parts plus non_individual add up to total; male/female/youth are derived from them
PARTS = ("male_adults", "female_adults", "male_youths", "female_youths")
TABLE = "project_mf_sheet_values"
REQUIRED = ("indicator_id", "indicator", "period_end", "total")
MAX_PRUNE_SHARE, MIN_PRUNE = 0.2, 2
ALLOW_PRUNE = {c.strip() for c in os.environ.get("FRAMEWORK_ALLOW_PRUNE", "").split(",") if c.strip()}
# tags every write so project_mf_sheet_values_history records where a change came from
SOURCE_HEADER = {"x-change-source": "framework-sync"}


class Safeguard(RuntimeError):
    """The sheet looks damaged; nothing was written for this project."""


def check_header(header):
    names = {h.strip() for h in header}
    missing = [h for h in REQUIRED if h not in names]
    if missing:
        raise Safeguard(f"required column(s) missing from the tab: {', '.join(missing)} — was a header renamed or deleted?")
COUNTY_TABLE = "project_mf_sheet_county_values"


def to_rows(project_id, header, rows):
    base = clean_rows(header, rows)                      # indicator_id, period_end, totals, M/F/Y, survival_pct ...
    idx = {h.strip(): i for i, h in enumerate(header)}
    extra = {}
    for r in rows:                                       # optional columns, keyed like clean_rows
        get = lambda h: (r[idx[h]].strip() if h in idx and idx[h] < len(r) else "")
        key = (get("indicator_id"), get("period_end")[:7])
        extra[key] = {col: num(get(h)) for h, col in EXTRA_NUM.items()}
        if all(h in idx for h in PARTS):
            ma, fa, my, fy = (num(get(h)) for h in PARTS)
            sm = lambda *xs: None if all(x is None for x in xs) else sum(x or 0 for x in xs)
            extra[key].update(male=sm(ma, my), female=sm(fa, fy), youth=sm(my, fy))
    out = []
    for b in base:
        b = dict(b)
        b.update(extra.get((b["indicator_id"], b["period_end"]), {k: None for k in EXTRA_NUM.values()}))
        b["project_id"] = project_id
        for col in KEEP_IF_ABSENT:
            if col not in idx:
                b.pop(col, None)
        out.append(b)
    return out


# Google allows 60 Sheets read requests per minute per service account. Each tab is one
# values.get request (gspread's open_by_key + worksheet + get_all_values took 2-3), reads are
# spaced READ_GAP_S apart, and a 429 / 5xx is retried after a pause instead of skipping the
# project (Dec 2026: several projects were skipped every night with 429 Quota exceeded).
READ_GAP_S = 1.1
RETRY_WAITS_S = (20, 40, 65)
_session, _client_email, _last_read = None, None, 0.0


def _sheets_session():
    global _session, _client_email
    if _session is None:
        from google.oauth2.service_account import Credentials
        from google.auth.transport.requests import AuthorizedSession
        raw = os.environ.get("GOOGLE_CREDENTIALS", "").strip()
        if not raw:
            raise RuntimeError("GOOGLE_CREDENTIALS not set")
        info = json.load(open(raw, encoding="utf-8")) if os.path.exists(raw) else json.loads(raw)
        creds = Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
        _session, _client_email = AuthorizedSession(creds), info.get("client_email")
    return _session


def read_values(sheet_id, tab):
    """All values of one tab as displayed (like gspread get_all_values): a list of equal-length rows."""
    global _last_read
    session = _sheets_session()
    rng = urllib.parse.quote("'" + tab.replace("'", "''") + "'", safe="")
    api = f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{rng}"
    for attempt in range(len(RETRY_WAITS_S) + 1):
        time.sleep(max(0.0, _last_read + READ_GAP_S - time.monotonic()))
        _last_read = time.monotonic()
        try:
            r = session.get(api, params={"valueRenderOption": "FORMATTED_VALUE"}, timeout=60)
        except Exception as e:                                   # network error: retry like a 5xx
            status, detail = None, f"{type(e).__name__}: {str(e)[:150]}"
        else:
            if r.ok:
                values = r.json().get("values", [])
                width = max((len(row) for row in values), default=0)
                return [[str(v) for v in row] + [""] * (width - len(row)) for row in values]
            status, detail = r.status_code, f"[{r.status_code}] {r.text[:150]}"
        if (status is None or status == 429 or status >= 500) and attempt < len(RETRY_WAITS_S):
            print(f"  {detail[:80]} — retrying {tab!r} in {RETRY_WAITS_S[attempt]}s")
            time.sleep(RETRY_WAITS_S[attempt])
            continue
        hint = f" — share the sheet (Viewer) with {_client_email}" if status in (403, 404) else ""
        raise RuntimeError(f"APIError: {detail}{hint}")


def read_sheet(sheet_id, tab):
    values = read_values(sheet_id, tab)
    return values[0], values[1:]


def mirror_counties(c, url, key, project_id, rows):
    """Upsert county rows and prune county-indicator-periods no longer in the county tabs."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for r in rows:
        r["project_id"] = project_id
        r["updated_at"] = now
    if rows:
        upsert(c, url, key, COUNTY_TABLE, rows, "project_id,county,indicator_id,period_end")
    live = {(r["county"], r["indicator_id"], r["period_end"]) for r in rows}
    existing = select_all(c, url, key, COUNTY_TABLE, f"county,indicator_id,period_end&project_id=eq.{project_id}")
    gone = [r for r in existing if (r["county"], r["indicator_id"], r["period_end"]) not in live] if rows else []
    for r in gone:
        delete_where(c, url, key, COUNTY_TABLE, f"project_id=eq.{project_id}&county=eq.{r['county']}"
                                                 f"&indicator_id=eq.{r['indicator_id']}&period_end=eq.{r['period_end']}")
    return len(rows), len(gone)


def county_rows(tabs_values, indicator_rows):
    """tabs_values: {tab: values}. indicator_rows: framework rows (for name -> indicator_id)."""
    id_by_name = {norm(r["indicator"]): r["indicator_id"] for r in indicator_rows if r.get("indicator")}
    out, report = [], []
    for tab, values in tabs_values.items():
        rows, unmatched = parse_iptt(values, id_by_name)
        for r in rows:
            r["county"] = tab
        out += rows
        report.append(f"{tab}: {len(rows)}" + (f" (unmatched: {unmatched})" if unmatched else ""))
    return out, report


def mirror(c, url, key, project_id, rows, code):
    """Upsert this project's rows and prune indicator-periods no longer in the sheet — unless the
    change looks like sheet damage (see Safeguards in the module docstring)."""
    existing = select_all(c, url, key, TABLE, f"indicator_id,period_end,end_target&project_id=eq.{project_id}")
    if not rows:
        if existing:
            raise Safeguard(f"the tab returned no indicator rows but {len(existing)} are in the platform — was it cleared?")
        return 0, 0
    live = {(r["indicator_id"], r["period_end"]) for r in rows}
    gone = [r for r in existing if (r["indicator_id"], r["period_end"]) not in live]
    if len(gone) > max(MIN_PRUNE, MAX_PRUNE_SHARE * len(existing)) and code not in ALLOW_PRUNE:
        ids = sorted({r["indicator_id"] for r in gone})
        raise Safeguard(f"{len(gone)} of {len(existing)} indicator-periods would be deleted "
                        f"({', '.join(ids[:8])}{' …' if len(ids) > 8 else ''}) — rows deleted or IDs changed? "
                        f"If intended, re-run with allow_prune={code}")
    before = {(r["indicator_id"], r["period_end"]): r.get("end_target") for r in existing}
    changed = [f"{r['indicator_id']} {r['period_end']}: {before[k]} -> {r.get('end_target')}"
               for r in rows if (k := (r["indicator_id"], r["period_end"])) in before
               and before[k] is not None and r.get("end_target") is not None
               and float(before[k]) != float(r["end_target"])]
    if changed:
        print(f"::warning::{code} end target changed — " + "; ".join(changed[:10]) + (" …" if len(changed) > 10 else ""))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for r in rows:
        r["updated_at"] = now
    upsert(c, url, key, TABLE, rows, "project_id,indicator_id,period_end")
    for r in gone:
        delete_where(c, url, key, TABLE, f"project_id=eq.{project_id}&indicator_id=eq.{r['indicator_id']}"
                                          f"&period_end=eq.{r['period_end']}")
    return len(rows), len(gone)


def stamp(c, url, key, project_id, error):
    hdr = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Prefer": "return=minimal"}
    body = {"last_error": error} if error else {"last_error": None,
            "last_synced_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    c.patch(f"{url}/rest/v1/project_mf_sheets?project_id=eq.{project_id}", headers=hdr, content=json.dumps(body))


def main():
    url, key = _load_env()
    with httpx.Client(timeout=120, headers=SOURCE_HEADER) as c:
        links = select_all(c, url, key, "project_mf_sheets",
                           "project_id,sheet_id,tab,label,county_tabs,projects(project_code)&source_table=eq.project_mf_sheet_values")
        if len(sys.argv) == 5 and sys.argv[1] == "--project" and sys.argv[3] == "--county-json":
            link = next((l for l in links if l["projects"]["project_code"] == sys.argv[2]), None)
            if not link:
                sys.exit(f"{sys.argv[2]} has no project_mf_sheets link")
            ind = select_all(c, url, key, TABLE, f"indicator_id,indicator&project_id=eq.{link['project_id']}")
            rows, report = county_rows(json.load(open(sys.argv[4], encoding="utf-8")), ind)
            n, gone = mirror_counties(c, url, key, link["project_id"], rows)
            print(f"{sys.argv[2]} counties: {n} rows loaded from JSON, {gone} pruned — " + "; ".join(report))
            return
        if len(sys.argv) == 5 and sys.argv[1] == "--project" and sys.argv[3] == "--csv":
            link = next((l for l in links if l["projects"]["project_code"] == sys.argv[2]), None)
            if not link:
                sys.exit(f"{sys.argv[2]} has no project_mf_sheets link with source_table=project_mf_sheet_values")
            data = list(csv.reader(open(sys.argv[4], encoding="utf-8")))
            check_header(data[0])
            n, gone = mirror(c, url, key, link["project_id"], to_rows(link["project_id"], data[0], data[1:]), sys.argv[2])
            stamp(c, url, key, link["project_id"], None)
            print(f"{sys.argv[2]}: {n} indicator-periods loaded from CSV, {gone} pruned")
            return
        failures, tripped = 0, []
        for link in links:
            code = link["projects"]["project_code"]
            try:
                header, rows = read_sheet(link["sheet_id"], link["tab"])
                check_header(header)
                out = to_rows(link["project_id"], header, rows)
                n, gone = mirror(c, url, key, link["project_id"], out, code)
                stamp(c, url, key, link["project_id"], None)
                print(f"{code}: {len({r['indicator_id'] for r in out})} indicators, {n} indicator-periods, "
                      f"{sum(r['total'] is not None for r in out)} with a value; {gone} pruned")
                if link.get("county_tabs"):
                    tabs = {}
                    for tab in link["county_tabs"]:
                        try:
                            tabs[tab] = read_values(link["sheet_id"], tab)
                        except RuntimeError as e:
                            print(f"::warning::{code} county tab {tab!r} not read — {e}")
                    if tabs:
                        rows, report = county_rows(tabs, out)
                        cn, cg = mirror_counties(c, url, key, link["project_id"], rows)
                        print(f"{code} counties: {cn} rows, {cg} pruned — " + "; ".join(report))
            except Safeguard as e:
                failures += 1
                tripped.append(code)
                stamp(c, url, key, link["project_id"], f"SAFEGUARD: {e}"[:300])
                print(f"::error::{code} ({link['label']}) NOT synced, safeguard — {e}. Keeping its last copy in Supabase.")
            except (RuntimeError, SystemExit) as e:
                failures += 1
                stamp(c, url, key, link["project_id"], str(e)[:300])
                print(f"::warning::{code} ({link['label']}) not refreshed — {e}. Keeping its last copy in Supabase.")
        print(f"done: {len(links) - failures}/{len(links)} framework sheets refreshed")
        if tripped:
            sys.exit(f"safeguard stopped {len(tripped)} framework(s): {', '.join(tripped)} — check those sheets")


if __name__ == "__main__":
    main()
