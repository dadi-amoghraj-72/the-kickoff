"""The demo page for the 30 Nov 2026 batch (D: a demo shows ONLY the new pieces, real data, through the real code). Writes docs/demo/tournaments.html.
Free: ESPN, Wikipedia and Jolpica only, no Claude. Each part is built by the same code the edition runs, with today forced or a real past morning chosen:
  NHL standings (today) · CONMEBOL table (the 2026 qualifiers' final table) · Rugby World Cup 2027 (today: the real draw, nothing played) and 2023 (filled in)
  · T20 World Cup 2026 final morning (the World Cup mode) · IPL 2026 final morning (table places, caps from our own tally) · WPL 2026 final morning
  · closing notes: the 2026 US Open, F1 2025, the 2025-26 Champions League and FA Cup finals.
Run: .venv/bin/python scripts/demo_tournaments.py   then   swift scripts/tools/shot.swift docs/demo/tournaments.html /tmp/demo.png 360"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import cricket, cricket_wc, f1, football_season, international, ipl, nhl, render, rwc, tennis  # noqa: E402
from kickoff.sources import espn, espn_cricket, espn_nhl, espn_tennis, jolpica, other_sports, wikipedia  # noqa: E402

SCRATCH = Path(sys.argv[1]) if len(sys.argv) > 1 else None        # optional: a folder with saved IPL/WPL tallies (saves 96 ESPN calls on a re-run)
now_real = datetime.now(timezone.utc)
sections = []


def note(text):
    return f'<p class="subhead">{render.esc(text)}</p>'


# ---- NHL: the real standings today, with the leaders (Saturdays) ----
got = nhl.run(None, date.today(), {}, espn_nhl.Source(), force=True)
sections.append({"id": "nhl", "title": "NHL", "html": note("Saturdays. Real data, shown today for the demo: the leaders as before, then the new standings.") + got["html"]})

# ---- CONMEBOL: the 2026 qualifiers' final table ----
cm = international.qualifying_table("CONMEBOL qualifying table", espn.standings_of("fifa.worldq.conmebol"))
sections.append({"id": "football", "title": "World Cup Qualifiers", "html": note("Real: the 2026 qualifiers' final table (the 2030 qualifiers have not begun). "
                 "It sits under the South American qualifiers' results on a morning they were played.") + "<h3>World Cup qualifiers (South America)</h3>" + cm})

# ---- Rugby World Cup ----
src = other_sports.Source()
s27 = src.rugby_table_of(rwc.LEAGUE, 2027)
missing = rwc.missing_pools(2027, s27)
h27 = rwc.block(2027, s27, [], now_real, force_all=True)
end23 = datetime(2023, 10, 29, 1, tzinfo=timezone.utc)
s23 = src.rugby_table_of(rwc.LEAGUE, 2023)
ev23 = [e for d in rwc.knockout_days(2023, end23) for e in src.rugby_on(rwc.LEAGUE, d).get("events", [])]
h23 = rwc.block(2023, s23, ev23, end23, force_all=True,
                details=lambda eid: rwc.match_detail(src.rugby_summary(rwc.LEAGUE, eid), src.rugby_plays(rwc.LEAGUE, eid)))
sections.append({"id": "other-sports", "title": "Rugby World Cup 2027", "html": '<h4 class="sport first">Rugby</h4>' + note(
    "Real, today: the 2027 draw with nothing played, so every table is at zero and the knockouts show the whole structure, faded, the first game bright with its "
    f"Singapore time. ESPN lists Pools {', '.join(p for p in 'ABCD')} so far; Pools {' and '.join(missing)} will show once ESPN adds them." if missing else
    "Real, today: the 2027 draw with nothing played.") + h27})
sections.append({"id": "other-sports", "title": "Rugby World Cup 2023, Filled In", "html": '<h4 class="sport first">Rugby</h4>' + note(
    "Real: the 2023 tournament, through the same code, the morning after the final (pools of five then, quarter-finals first; 2027 adds a round of 16 and the "
    "best-thirds table). On a real morning only the pools that played are shown.") + h23})

# ---- Cricket: three real mornings through cricket.run ----
cs = espn_cricket.Source()


def cricket_morning(day, st, extras_fn=None, tournament_fn=None, only=None):
    """cricket.run for the morning of `day` (SGT), the matches from ESPN's feed for that day and the day before, nothing bought from CricketData."""
    now = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) - timedelta(minutes=45)          # 7:15am SGT
    feed = espn_cricket.Feed()
    lo, hi = (day - timedelta(days=2)).isoformat(), day.isoformat()      # ESPN's live header also brings today's matches: only that morning's are kept
    return cricket.run(now, espn.window_start(day), st, lambda: ([], 0), lambda i: (None, 0), lambda used: 0, espn_card=cs.feed_card, espn_table=cs.feed_table,
                       espn_extra=lambda ms: [m for m in cricket.espn_matches(feed, now) if lo <= m["dateTimeGMT"][:10] <= hi and (not only or cricket.classify(m).get("label") == only)], extras_fn=extras_fn, tournament_fn=tournament_fn)


wc = cricket_morning(date(2026, 3, 9), {}, tournament_fn=cricket_wc.tournament_fn(cs.feed_standings, cs.series_on), only="T20 World Cup")
sections.append({"id": "cricket", "title": "T20 World Cup 2026", "html": note(
    "Real: the morning after the final, through the edition's own code. The World Cup has its own header; under its results, the table of the latest stage of the "
    "sides that played, then the knockouts. For 2027 the same layout carries the two groups of six, the best fourth-placed side and the Super 7.") + wc["html"]})

wiki = wikipedia.Source()
feed = espn_cricket.Feed()
saved = {}
if SCRATCH:
    for k, f in (("tally", "ipl_tally.json"), ("wpl_tally", "wpl_tally.json")):
        try:
            saved[k] = json.loads((SCRATCH / f).read_text())
        except Exception:
            pass
# The places beside the names come from the last table shown (the morning before); in the playoffs the table no longer moves, so the final morning's own table
# stands in for the morning before it here.
eve = cricket_morning(date(2026, 6, 1), {"ipl": dict(saved)}, extras_fn=ipl.extras_for(2026, wiki, feed), only="IPL")
fin = cricket_morning(date(2026, 6, 1), {"ipl": {k: v for k, v in eve["state"]["ipl"].items() if k != "closed"}, "positions": eve["state"]["positions"]},
                      extras_fn=ipl.extras_for(2026, wiki, feed), only="IPL")
sections.append({"id": "cricket", "title": "IPL 2026", "html": note(
    "Real: the morning after the 2026 final, the WBBL layout with the full scorecard. New: each side's table place going into the match, \"(3)\", from the "
    "previous edition's table, and the Orange and Purple Caps from our own tally of every match's scorecard (Wikipedia is now the backup). The closing note "
    "and the caps were there before.") + fin["html"]})

wpl_eve = cricket_morning(date(2026, 2, 6), {"ipl": dict(saved)}, extras_fn=ipl.extras_for(2026, wiki, feed), only="WPL")
wpl = cricket_morning(date(2026, 2, 6), {"ipl": {k: v for k, v in wpl_eve["state"]["ipl"].items() if k != "wpl_closed"}, "positions": wpl_eve["state"]["positions"]}, extras_fn=ipl.extras_for(2026, wiki, feed), only="WPL")
sections.append({"id": "cricket", "title": "WPL 2026", "html": note(
    "Real: the morning after the 2026 WPL final. The WPL's source is ESPN's feed, the same as every other league (checked on this season); the caps come "
    "from our own tally too (there is no Wikipedia backup for the WPL).") + wpl["html"]})

# ---- Closing notes ----
closing = ""
us = next((e for e in espn_tennis.Source().slam_events(datetime(2026, 9, 14, tzinfo=timezone.utc)) if e["name"] == "US Open"), None)
if us:
    closing += "<h3>Tennis · US Open 2026</h3>" + tennis.slam_closing(us, tennis.matches_of(us), datetime(2026, 9, 14, tzinfo=timezone.utc))
api = jolpica.Api()
sched = api.schedule("2025") if hasattr(api, "schedule") else []
try:
    ds, cs_ = api.driver_standings("2025", 24), api.constructor_standings("2025", 24)
    h, _ = f1.season_closing(ds, cs_, sched, 24, "2025")
    closing += "<h3>F1 · 2025</h3>" + h
except Exception as e:
    closing += f'<p class="muted">F1 2025 standings not available here ({type(e).__name__}).</p>'
for slug, comp, d in (("uefa.champions", "Champions League", date(2026, 5, 31)), ("eng.fa", "FA Cup", date(2026, 5, 17))):
    closing += f"<h3>{comp}</h3>" + football_season.final_note(comp, espn.recent_results(slug, d), espn.season_year(d))
sections.append({"id": "quiet", "title": "Season-Closing Notes", "html": note(
    "Real, from the last finals. New: the Grand Slam note (once both singles finals are played) and the F1 season note (after the last race). The Champions "
    "League and FA Cup notes were already built, so they are shown as they are.") + closing})

ed = {"date": date.today().isoformat(), "dummy": False, "headlines": [], "sections": sections, "built": now_real.strftime("%Y-%m-%dT%H:%M:%SZ"), "claude": "off"}
(ROOT / "docs/demo/tournaments.html").write_text(render.render_edition(ed))
print("wrote docs/demo/tournaments.html")
