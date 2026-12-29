"""On Today and Games to Watch: what is still to come, in Singapore time, from the fixtures kickoff/fixtures.py collects.

  On Today        the next 24 hours until the next edition at 7am: "Don't Miss" (up to three big games, D 2026-11-07), "While You're Up" (sun, 7am to 11pm SGT)
                  then "Overnight" (moon, 11pm to 7am); the Don't Miss games are also marked in rust in the time list
  In The Week Ahead  Mondays only: the rest of the week, grouped by day (D's teams, playoffs and finals, derbies, top-of-the-table clashes, tracked NBA stars facing each other,
                  every F1 race, the late rounds of a Slam)

Plain rules in code; every time is SGT. A block with nothing in it is left out."""
import re
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from kickoff import fixtures, importance
from kickoff import render as r

SGT = ZoneInfo("Asia/Singapore")
SUN_FROM, SUN_TO = 7, 23          # "While you're up" is 7am to 11pm SGT, "Overnight" 11pm to 7am (D, 2026-11-05)
MAX_TODAY = 12
MAX_DONT_MISS = 3
MAX_WATCH = 12          # D, 2026-11-09: room for the NFL prime-time games beside D's teams
WATCH_PER_SPORT = 4       # one sport never fills the week (D's teams and finals excepted)


def tag(when):
    """'sun' (While you're up) or 'moon' (Overnight) for a UTC datetime."""
    return "sun" if SUN_FROM <= when.astimezone(SGT).hour < SUN_TO else "moon"


def clock(when):
    t = when.astimezone(SGT)
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d}{'am' if t.hour < 12 else 'pm'}" if t.minute else f"{h}{'am' if t.hour < 12 else 'pm'}"


def day_end(day):
    """The next edition: 7am SGT on the day after `day`, as UTC."""
    return datetime.combine(day + timedelta(days=1), time(SUN_FROM), SGT).astimezone(timezone.utc)


def pick_today(found, cap=MAX_TODAY):
    """The lines for On Today: the highest scores if there are more than `cap`, then back in time order."""
    best = sorted(found, key=lambda f: ("decider" not in f["flags"], -f["score"], f["when"]))[:cap]      # a title decider is never cut
    return sorted(best, key=lambda f: f["when"])


def the_final(found):
    """The day's title decider that has not started (the biggest, when there are two), or None (queue item 6; D, 12 Dec 2026: "today being the NBA Cup final, why is
    it not very clearly highlighted?"). Its lines carry class "final": the opening leads with it and it is Watch Tonight."""
    todo = [f for f in found if "decider" in f["flags"] and "live" not in f["flags"]]
    return min(todo, key=lambda f: (-f["score"], f["when"])) if todo else None


FINAL_LI = re.compile(r'<li class="(?:big )?final">.*?</li>', re.S)


def shown_once(html, watch):
    """On Today under its Watch Tonight box: the final is in the box, so its other lines go, and a heading left empty goes too. Unchanged when the box is about something else."""
    text = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()  # noqa: E731
    lines = FINAL_LI.findall(html)
    if not lines or not any(text(x) in text(watch) for x in lines):
        return html
    return re.sub(r"<h3>[^<]*</h3><ul[^>]*></ul>", "", FINAL_LI.sub("", html))


def _line(f, with_day=False, big=False, final=False):
    t = f["when"].astimezone(SGT)
    stamp = "Under way" if "live" in f["flags"] else "All day" if "dateonly" in f["flags"] else clock(f["when"])
    names = (["big"] if big else []) + (["final"] if final else [])
    cls = f' class="{" ".join(names)}"' if names else ""
    return f'<li{cls}><span class="when">{(t.strftime("%a ") if with_day else "")}{stamp}</span> {r.esc(f["text"])}</li>'


def plain_line(f):
    """'Under way · Cricket: A v B', '9:15am · NFL: A at B' or 'All day · Golf: ...' as one text line (the Telegram ping's Today block)."""
    stamp = "Under way" if "live" in f["flags"] else "All day" if "dateonly" in f["flags"] else clock(f["when"])
    return f"{stamp} \u00b7 {f['text']}"


def is_big(f):
    """A Don't Miss game (D, 2026-11-07): D's teams (Arsenal, India, the Jaguars and Steelers; not a plain NBA or MLB regular-season game), a semi-final or final or playoff,
    a derby or a top-of-the-table clash, the F1 race, qualifying and sprint (not practice). A listed club's ordinary game is not one."""
    if f["sport"] == "f1":
        return f["text"].endswith(("Race", "Qualifying", "Sprint"))        # qualifying and the sprint too (D, 2026-11-08: the Brazilian GP qualifying was missed among the football)
    if f["sport"] in ("nba", "mlb") and f["stage"] == "regular":
        return bool(f["flags"] & {"derby", "clash"})
    return f["mine"] or f["stage"] in ("final", "knockout", "playoff") or bool(f["flags"] & {"derby", "clash"})


def dont_miss(chosen, cap=MAX_DONT_MISS):
    """Up to `cap` big games still to start, the most important first by score, then shown in time order. A game under way at 6:15 is over by breakfast
    (queue item 11: on 26 Dec the only line was Bills at Broncos, in its second quarter); it stays in the time list."""
    ranked = sorted((f for f in chosen if is_big(f) and "live" not in f["flags"]), key=lambda f: ("decider" not in f["flags"], -f["score"], f.get("ranks", 99), f["when"]))      # equal scores: the higher-placed clubs first
    best = ranked[:cap]
    for must in (f for f in ranked if f["sport"] == "chess" and f not in best):          # the world championship game always has a place (D, 2026-11-23): it replaces the lowest pick
        best = best[:cap - 1] + [must]
    return sorted(best, key=lambda f: f["when"])


def today_html(found):
    """'Don't Miss', then 'While You're Up' then 'Overnight'; '' when nothing matters today. The Don't Miss games stay in the time list too, marked in rust."""
    chosen = pick_today(found)
    if not chosen:
        return ""
    first_day = chosen[0]["when"].astimezone(SGT).date()
    other_day = lambda f: f["when"].astimezone(SGT).date() != first_day  # noqa: E731
    picks, final = dont_miss(chosen), the_final(chosen)
    out = ""
    if picks:
        out += '<h3>\u2605 Don\'t Miss</h3><ul class="standouts ontoday dontmiss">' + "".join(_line(f, other_day(f), big=True, final=f is final) for f in picks) + "</ul>"
    for which, heading in (("sun", "\u2600\ufe0e While You're Up"), ("moon", "\u263e Overnight")):
        rows = [f for f in chosen if ("sun" if "live" in f["flags"] else tag(f["when"])) == which]      # 23 Dec 2026: a 6am game, under way at 6:15, sat under tonight's Overnight
        if rows:
            out += f'<h3>{heading}</h3><ul class="standouts ontoday">' + "".join(_line(f, other_day(f), big=any(f is p for p in picks), final=f is final) for f in rows) + "</ul>"
    return out


def watch_pick(found, cap=MAX_WATCH):
    """Games to Watch: D's teams, every playoff/knockout/final, derbies, top-of-the-table clashes, tracked NBA stars facing each other, every F1 race, a Slam's late rounds."""
    wanted = [f for f in found if f["mine"] or f["stage"] in ("final", "knockout", "playoff") or f["flags"] & {"derby", "clash", "stars"}
              or (f["sport"] == "nfl" and "night" in f["flags"])]                      # the NFL's prime-time games: Thursday, Sunday and Monday nights (D, 2026-11-09)
    wanted = [f for f in wanted if not (f["sport"] == "f1" and f["text"].endswith("Qualifying")) and (f["mine"] or f["score"] >= importance.MIN_SCORE or "night" in f["flags"])      # F1: the race, not every session
              and not (f["sport"] in ("nba", "mlb") and f["stage"] == "regular" and "stars" not in f["flags"])]        # a plain NBA game of D's teams is On Today, not the week's big games
    best, per = [], {}
    for f in sorted(wanted, key=lambda f: (-f["score"], f["when"])):
        if len(best) < cap and (per.get(f["sport"], 0) < WATCH_PER_SPORT or (f["mine"] and f["sport"] != "nba") or f["stage"] == "final"):   # NBA at most 4 too: six NBA lines pushed MNF out (D, 2026-11-09)
            per[f["sport"]] = per.get(f["sport"], 0) + 1
            best.append(f)
    return sorted(best, key=lambda f: f["when"])


def watch_html(found):
    """Grouped by day: a small heading per day, then 'time · game'."""
    chosen = watch_pick(found)
    if not chosen:
        return ""
    out, current = "", None
    for f in chosen:
        d = f["when"].astimezone(SGT).date()
        if d != current:
            out += ("</ul>" if current else "") + f'<p class="subhead">{d.strftime("%a %-d %b")}</p><ul class="standouts ontoday">'
            current = d
        out += _line(f)
    return '<h3>In The Week Ahead</h3>' + out + "</ul>"


def build(src, now, day, mine_nba=(), tracked_nba=()):
    """{"html", "today", "watch", "failed"}. now: UTC; day: the edition's date in Singapore. Games to Watch is added on Mondays and covers the six days after today."""
    end = day_end(day)
    today, failed = fixtures.collect(src, now, end, day.weekday(), mine_nba, tracked_nba=tracked_nba)
    html = today_html(today)
    watch = []
    if day.weekday() == 0:
        watch, failed2 = fixtures.collect(src, end, end + timedelta(days=6), day.weekday(), mine_nba, watch=True, tracked_nba=tracked_nba)
        failed = sorted(set(failed) | set(failed2))
        html += watch_html(watch)
    return {"html": html, "today": today, "watch": watch, "failed": failed}
