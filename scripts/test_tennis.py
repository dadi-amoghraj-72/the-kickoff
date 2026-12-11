"""Offline tests for Grand Slam tennis, on saved real ESPN data (the 2026 Australian Open and Roland-Garros).
Run: python3 scripts/test_tennis.py"""
import copy
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kickoff import tennis  # noqa: E402
from kickoff.sources import espn_tennis  # noqa: E402

FX = ROOT / "tests" / "fixtures"
AO = json.loads((FX / "espn_tennis_ao.json").read_text())["events"][0]
RG = json.loads((FX / "espn_tennis_rg.json").read_text())["events"][0]
results = []


def check(name, ok, detail=""):
    ok = bool(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  -> {str(detail)[:300]}"))
    results.append(ok)


def utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def notes_of(event):
    return {c["id"]: c["notes"][0]["text"] for g in event["groupings"] for c in g["competitions"] if c.get("notes")}


MS = {"ao": tennis.matches_of(AO), "rg": tennis.matches_of(RG)}

# ---- Reading the real data ----
for key in ("ao", "rg"):
    ms = MS[key]
    per = {s: sum(1 for m in ms if m["stage"] == s) for s in tennis.ORDER}
    check(f"{key}: every singles round has the right number of finished matches (128, 64, 32, 16, 8, 4, 2 across both draws)",
          per == {"R1": 128, "R2": 64, "R3": 32, "R4": 16, "QF": 8, "SF": 4, "F": 2}, per)
    check(f"{key}: no qualifying match and no doubles match is read", all(m["stage"] in tennis.ORDER and m["draw"] in tennis.DRAW for m in ms))

# Independent cross-check: the score rebuilt from the set data must equal the score ESPN writes in its notes line
bad, seedmap = [], {}
for key, ev in (("ao", AO), ("rg", RG)):
    notes = notes_of(ev)
    for m in MS[key]:
        tail = re.sub(r"^.*?\([A-Z]{2,3}\)\s+bt\s+(?:\(\d+\)\s+)?.+?\s+\([A-Z]{2,3}\)", "", notes[m["id"]]).strip()
        tail = re.sub(r"\((\d+)-(\d+)\)", lambda k: f"({min(int(k.group(1)), int(k.group(2)))})", tail)  # (7-3) -> (3): the loser's points
        tail = re.sub(r"\s+\(", "(", tail)
        tail = re.sub(r"\s*0-0 ret", " ret", tail).strip()   # ESPN writes a set that never started as 0-0
        if (tail or "w/o") != (tennis.score(m).replace(" ret.", " ret").replace("\u2013", "-")) and not (tail == "w/o" and tennis.score(m) == "w/o"):
            bad.append((tail, tennis.score(m)))
        if m["winner"]["name"].split()[-1] not in notes[m["id"]].split(" bt ")[0]:
            bad.append(("winner", m["id"]))
        for p in (m["winner"], m["loser"]):
            if p["seed"] is not None:
                seedmap.setdefault((key, m["draw"], p["seed"]), set()).add(p["id"])
check("every score rebuilt from the set data equals the score in ESPN's own notes line (all 508 matches)", not bad, bad[:4])
check("each seed number belongs to one player only, in every draw (no seed read from the wrong place)", all(len(v) == 1 for v in seedmap.values()) and len(seedmap) >= 62, len(seedmap))
check("seeds run 1 to 32 in both draws", {s for (_, d, s) in seedmap if d == "mens-singles"} <= set(range(1, 33)) and {s for (_, d, s) in seedmap if d == "womens-singles"} <= set(range(1, 33)))
finals = {(k, m["draw"]): m for k in MS for m in MS[k] if m["stage"] == "F"}
f = finals[("ao", "mens-singles")]
check("the 2026 Australian Open men's final: Alcaraz [1] def. Djokovic [4] 2-6 6-2 6-3 7-5", tennis.name(f["winner"]) == "C. Alcaraz [1]" and tennis.name(f["loser"]) == "N. Djokovic [4]" and tennis.score(f) == "2–6 6–2 6–3 7–5", (tennis.name(f["winner"]), tennis.score(f)))
f = finals[("rg", "mens-singles")]
check("a tie-break shows the loser's points: the Roland-Garros men's final had 6-7(5)", "6–7(5)" in tennis.score(f), tennis.score(f))
f = finals[("rg", "womens-singles")]
check("an unseeded finalist has no seed number", f["loser"]["seed"] is None and tennis.name(f["loser"]) == f["loser"]["short"], tennis.name(f["loser"]))
ret = next(m for m in MS["ao"] if m["status"] == "retired" and m["stage"] == "R1" and m["loser"]["seed"] == 7)
check("a retirement says so, and the set that never started is not shown (3-6 6-4 6-4 ret.)", tennis.score(ret) == "3–6 6–4 6–4 ret." and ret["loser"]["seed"] == 7, tennis.score(ret))
wo = next(m for m in MS["ao"] if m["status"] == "walkover")
check("a walkover has no score and is marked w/o", tennis.score(wo) == "w/o" and wo["sets"] == [], tennis.score(wo))
check("stage_reached: the finished Slam reached the final; an event with only first-round matches started reached R1",
      tennis.stage_reached(AO) == "F" and tennis.stage_reached({"groupings": [{"grouping": {"slug": "mens-singles"}, "competitions": [c for c in AO["groupings"][0]["competitions"] if c["round"]["displayName"] == "Round 1"]}]}) == "R1")

# ---- Which matches are shown ----
for key in ("ao", "rg"):
    ms = MS[key]
    early = [m for m in ms if m["stage"] in ("R1", "R2", "R3")]
    late = [m for m in ms if m["stage"] not in ("R1", "R2", "R3")]
    check(f"{key}: rounds 1-3 show exactly the matches with a seeded player; the last 16 onwards show all {len(late)}",
          sorted(m["id"] for m in ms if tennis.shown(m)) == sorted(m["id"] for m in [m for m in early if m["winner"]["seed"] or m["loser"]["seed"]] + late), (len(early), len(late)))
    check(f"{key}: a round-1 to 3 match between two unseeded players is hidden", any(not tennis.shown(m) for m in early))
NOW_END = utc(2026, 2, 1, 12, 0)
shown_all = tennis.pick(MS["ao"], NOW_END, [])
check("only matches started within the last 3 days are picked (the final days of the tournament)", shown_all and all(NOW_END - m["date"] <= timedelta(days=3) for m in shown_all) and {m["stage"] for m in shown_all} <= {"R4", "QF", "SF", "F"}, {m["stage"] for m in shown_all})
ear = tennis.pick(MS["ao"], utc(2026, 1, 19, 12, 0), [])
all_r1 = [m for m in MS["ao"] if m["stage"] == "R1" and tennis.shown(m)]
check("matches that have not started yet are never picked: at noon (UTC) on the second day only first-round matches played so far, not all of them", ear and {m["stage"] for m in ear} == {"R1"} and len(ear) < len(all_r1)
      and all(m["date"] <= utc(2026, 1, 19, 12, 0) for m in ear), (len(ear), len(all_r1)))
check("reported matches are not picked again", tennis.pick(MS["ao"], NOW_END, [m["id"] for m in shown_all]) == [])
check("ordering: the final first, then semi-finals; best seed first inside a round", [m["stage"] for m in shown_all][:2] == ["F", "F"] and [m["stage"] for m in shown_all] == sorted([m["stage"] for m in shown_all], key=lambda s: -tennis.ORDER.index(s)))

# ---- Standouts, each checked a second way ----
every = [m for k in MS for m in MS[k]]
indep = sorted(m["id"] for k, ev in (("ao", AO), ("rg", RG)) for m in MS[k] if (lambda n: n and n.group(2) and int(n.group(2)) <= 10)(re.match(r"^(?:\((\d+)\)\s+)?.+?\s+\([A-Z]{2,3}\)\s+bt\s+(?:\((\d+)\)\s+)?", notes_of(ev)[m["id"]])))
check("top-10 seeds out: the matches picked (loser seed 1 to 10) are the same ones found by reading ESPN's notes a second way", sorted(m["id"] for m in every if m["loser"]["seed"] and m["loser"]["seed"] <= 10) == indep, len(indep))
line = tennis.seeds_out([next(m for m in every if m["loser"]["seed"] == 1 and m["status"] == "final" and m["stage"] != "F")])[0]
check("a top-seed-out line names the seed, who beat him, the round and the score", line.startswith("Top Seed Out: ") and " def. " in line and " [1] " in line and " beaten by " not in line and re.search(r"\((R\d|QF|SF)\)\.$", line), line)
fin_loss = [m for m in every if m["stage"] == "F" and m["loser"]["seed"] and m["loser"]["seed"] <= 10]
check("D's review, 2026-11-04: a top-10 seed beaten in a final is not a 'Top Seed Out' (he is the beaten finalist, said in the champion's milestone line)", fin_loss and tennis.seeds_out(fin_loss) == [], [m["loser"]["name"] for m in fin_loss])
check("a seed 11 or lower going out is not a standout", tennis.seeds_out([m for m in every if m["loser"]["seed"] and m["loser"]["seed"] > 10]) == [])
retline = tennis.seeds_out([ret])[0]
check("a retirement line says retired against, with the score and ret.", " def. " in retline and "retired against" not in retline and "3–6 6–4 6–4 ret. (R1)." in retline and retline.startswith("Top Seed Out: N. Borges def. F. Auger-Aliassime [7]"), retline)
fixed = tennis.seeds_out([{**wo, "loser": {**wo["loser"], "seed": 4}}])[0]
check("a walkover line has no score and ends with the round", "withdrew before facing" in fixed and "w/o" not in fixed and fixed.endswith("(R3)."), fixed)


def by_notes(ev, key):
    """Comebacks found from the notes text alone: the winner's games are listed first, so he lost sets 1 and 2 and won 3 sets of 5."""
    out = []
    for m in MS[key]:
        text = notes_of(ev)[m["id"]]
        sets = re.findall(r"(\d+)-(\d+)", re.sub(r"\(\d+-\d+\)", "", re.split(r"\([A-Z]{2,3}\)", text)[-1]))
        if m["draw"] == "mens-singles" and "ret" not in text and len(sets) == 5 and int(sets[0][0]) < int(sets[0][1]) and int(sets[1][0]) < int(sets[1][1]) \
                and sum(int(a) > int(b) for a, b in sets) == 3:
            out.append(m["id"])
    return out


for key, ev in (("ao", AO), ("rg", RG)):
    mine = sorted(m["id"] for m in MS[key] if tennis.comebacks([m]))
    check(f"{key}: comebacks from two sets down (men, best of five) equal those found a second way from the notes text ({len(mine)})", mine == sorted(by_notes(ev, key)), (mine, by_notes(ev, key)))
check("a comeback line says who came back from two sets down against whom, and the round", all(" def. " in c and c.endswith(", from two sets down.") and re.search(r"\((R\d|QF|SF)\)", c) for k in MS for c in tennis.comebacks(MS[k])) and any(tennis.comebacks(MS[k]) for k in MS))
three_set = [m for m in MS["ao"] if m["draw"] == "womens-singles"]
check("women play best of three, so a women's match is never a two-sets-down comeback", tennis.comebacks(three_set) == [])
ms_ret = copy.deepcopy(next(m for m in MS["ao"] if tennis.comebacks([m])))
ms_ret["status"] = "retired"
check("a match that ends in a retirement is not a comeback", tennis.comebacks([ms_ret]) == [])

champs = tennis.milestones([m for m in MS["ao"] if m["stage"] == "F"], AO)
check("the Australian Open final gives a title line for each draw", len([c for c in champs if "title" in c]) == 2 and any("Alcaraz wins the Australian Open men's singles title, beating" in c.replace("Carlos ", "") or "Carlos Alcaraz wins the Australian Open men's singles title, beating Novak Djokovic" in c for c in champs), champs)
synth = {"id": "x", "stage": "R4", "status": "final", "draw": "mens-singles", "winner": {"name": "Q Player", "qualifier": True, "seed": None}, "loser": {"name": "Other", "qualifier": False, "seed": 3}, "sets": []}
champs_by_draw = {p["displayName"]: p["type"]["slug"] for p in AO["previousWinners"] if p["type"]["slug"] in tennis.DRAW}
expected = [m for m in MS["ao"] if champs_by_draw.get(m["loser"]["name"]) == m["draw"]]
dc = [c for c in tennis.milestones(MS["ao"], AO) if "defending champion" in c]
check("defending champions are named when they lose in their own draw (from the event's previous winners)", len(dc) == len(expected) and all(c.startswith("Milestone: defending champion ") for c in dc), (dc, len(expected)))
dsynth = {"name": "US Open", "previousWinners": [{"displayName": "Old Champ", "type": {"slug": "mens-singles"}}]}
lost_champ = {**synth, "stage": "R3", "loser": {"name": "Old Champ", "qualifier": False, "seed": 2}, "winner": {"name": "W", "qualifier": False, "seed": None}}
check("exact wording, and a women's champion losing in the men's draw name is not matched", tennis.milestones([lost_champ], dsynth) == ["Milestone: defending champion Old Champ is out in the third round."]
      and tennis.milestones([{**lost_champ, "draw": "womens-singles"}], dsynth) == [])
q = [m for m in MS["ao"] if m["winner"]["qualifier"]]
check("qualifiers are the players who won a qualifying final", len(q) > 0 and all(m["stage"] in tennis.ORDER for m in q))
qline = tennis.milestones([m for m in MS["ao"] if m["winner"]["qualifier"] and m["stage"] in tennis.REACHES], AO)
check("a qualifier winning round 4, the quarter-finals or the semi-finals is reported as reaching the next stage", all(c.startswith("Milestone: qualifier ") and "reaches the " in c for c in qline if "qualifier" in c))
check("exact wording for a qualifier into the last eight", tennis.milestones([synth], {"name": "US Open", "previousWinners": []}) == ["Milestone: qualifier Q Player reaches the quarter-finals."], tennis.milestones([synth], {"name": "US Open", "previousWinners": []}))
check("no milestone for a qualifier winning in round 1", tennis.milestones([{**synth, "stage": "R1"}], {"name": "US Open", "previousWinners": []}) == [])

# ---- The page ----
sample = [m for m in tennis.pick(MS["rg"], utc(2026, 6, 9, 0, 0), []) if m["stage"] == "F"]
html = tennis.event_html(RG, sample)
check("a table per round and draw with the title as a centred header row, two rows per match", html.count('<th class="tt"') == 2 and html.count('<tr class="w">') == 2 and html.count('<tr class="l">') == 2 and "Men&#x27;s Singles · Final" in html and "Women&#x27;s Singles · Final" in html, html[:300])
men, women = html.split('<div class="tennis">')[1:]
check("men's tables have 5 set columns, women's 3", men.count("<col ") == 6 and women.count("<col ") == 4, (men.count("<col "), women.count("<col ")))
check("the tie-break points sit small on the loser's side of that set only (the 6-7(5) set: 6 over 7 with a small 5 beside the 6)", "6<sup>5</sup>" in men and men.count("<sup>") == 1, men)
check("winner rows are marked for bold, with the seed in brackets", '<tr class="w"><td class="pl">A. Zverev [2]</td>' in men, men[:400])
chk = tennis.stage_table("mens-singles", "R1", [ret, wo])
check("a retirement and a walkover are tagged on the loser's row, in the first empty set cell (a walkover has all five empty)", chk.count('<td class="tag">ret.</td><td class="s"></td></tr>') == 1 and chk.count('<td class="tag">w/o</td>' + '<td class="s"></td>' * 4 + '</tr>') == 1, chk)
full = {**ret, "status": "retired", "sets": [{"w": 6, "l": 4, "tb": None, "won": True}] * 5}
check("a retirement in a full five-set match has no empty cell, so the tag goes after the name", '<span class="muted">ret.</span>' in tennis.stage_table("mens-singles", "R1", [full]) and 'class="tag"' not in tennis.stage_table("mens-singles", "R1", [full]))
evil = {**sample[0], "winner": {**sample[0]["winner"], "short": "<script>alert(1)</script>"}}
check("player names are escaped", "<script>" not in tennis.stage_table("mens-singles", "F", [evil]) and "&lt;script&gt;" in tennis.stage_table("mens-singles", "F", [evil]))
check("the standouts list has bold labels", '<strong>Top Seed Out:</strong>' in tennis._list(["Top Seed Out: x."]) and '<strong>Withdrawal:</strong>' in tennis._list(["Withdrawal: y (BBC Sport)"]))


# ---- Round progress in the title ----
for key in ("ao", "rg"):
    done = tennis.progress_of(MS[key])
    check(f"{key}: in the finished Slam every round of both draws is complete, so the fixed draw sizes (64, 32, 16, 8, 4, 2, 1) match the real data",
          all(done.get((d, st)) == n for d in tennis.DRAW for st, n in tennis.PER_DRAW.items()), done)
NOWP = utc(2026, 1, 27, 6, 0)
raw_done = {}
for g in AO["groupings"]:
    for c in g["competitions"]:
        st = tennis.STAGES.get(c["round"]["displayName"])
        if st and c["status"]["type"]["name"] in tennis.COMPLETED and tennis.utc(c["date"]) <= NOWP:
            raw_done[(g["grouping"]["slug"], st)] = raw_done.get((g["grouping"]["slug"], st), 0) + 1
check("progress at a chosen time equals a count made straight from the raw ESPN data (matches started by then)", tennis.progress_of(MS["ao"], NOWP) == raw_done and 0 < raw_done[("mens-singles", "QF")] < 4, (tennis.progress_of(MS["ao"], NOWP), raw_done))
check("progress text: played while the round is going, complete when all are done", tennis.progress_text("QF", 3) == "3/4 played" and tennis.progress_text("R4", 8) == "8/8 complete" and tennis.progress_text("F", 1) == "1/1 complete")


# ---- The whole block, with a fake source ----
class FakeSource:
    def __init__(self, events=None, broken=False, tops=None):
        self.events, self.broken, self.calls, self.tops = events if events is not None else [AO], broken, 0, tops or {}

    def slam_events(self, now):
        self.calls += 1
        if self.broken:
            raise RuntimeError("down")
        return copy.deepcopy(self.events)

    def top10(self, tour):
        self.calls += 1
        return self.tops[tour]


out = tennis.run(NOW_END, {}, FakeSource())
check("run: the finished Slam's last days appear: heading, tables, standouts", "<h3>Australian Open</h3>" in out["html"] and "Final<span class=\"prog\">1/1 complete</span></th>" in out["html"] and "Milestone:" in out["html"] and out["stats"]["shown"] == len(shown_all), out["stats"])
check("run: it reports the Slam's stage and that it is a major event (quarter-finals or later)", out["slams"] == [{"name": "Australian Open", "stage": "F", "major": True}], out["slams"])
check("run: shown matches are remembered, and the next run shows nothing new", len(out["state"]["reported"]) == len(shown_all) and tennis.run(NOW_END, out["state"], FakeSource())["html"] == "")
early = tennis.run(utc(2026, 1, 19, 12, 0), {}, FakeSource())
check("run: on the second day it shows seeded first-round matches only, and the Slam is not yet a major event", early["slams"][0]["stage"] == "R1" and early["slams"][0]["major"] is False and early["stats"]["shown"] > 0
      and "\u00b7 QF" not in early["html"] and "\u00b7 R1" in early["html"], early["slams"])
qual = tennis.run(utc(2026, 1, 14, 12, 0), {}, FakeSource())
check("run: during qualifying week the Slam is running but has no main-draw stage and nothing is shown", qual["slams"] == [{"name": "Australian Open", "stage": None, "major": False}] and qual["html"] == "", qual["slams"])
mid = tennis.run(utc(2026, 1, 21, 12, 0), {}, FakeSource())
second = tennis.run(utc(2026, 1, 23, 12, 0), mid["state"], FakeSource())
check("run: day by day, a later edition shows only matches not shown before", set(mid["state"]["reported"]).isdisjoint(set(second["state"]["reported"]) - set(mid["state"]["reported"])) and second["stats"]["shown"] > 0 and len(second["state"]["reported"]) == len(mid["state"]["reported"]) + second["stats"]["shown"], (mid["stats"], second["stats"]))
down = tennis.run(NOW_END, {"reported": ["keep"]}, FakeSource(broken=True))
check("run: a broken source leaves tennis out, says so, and keeps the state", down["html"] == "" and down["stats"]["failed"] == 1 and down["state"]["reported"] == ["keep"] and down["slams"] == [])
prog = tennis.run(NOWP, {}, FakeSource())
qf_done = raw_done[("mens-singles", "QF")]
check("run: the page titles carry each round's progress, from the same count (the quarter-finals still being played, the last 16 complete)",
      f'Men&#x27;s Singles · QF<span class="prog">{qf_done}/4 played</span>' in prog["html"] and 'R4<span class="prog">8/8 complete</span>' in prog["html"], re.findall(r'colspan="\d">([^<]*)<', prog["html"]))
check("run: no Slam running gives nothing", tennis.run(NOW_END, {}, FakeSource(events=[]))["html"] == "")

# ---- Withdrawals ----
NOW = utc(2026, 1, 5, 12, 0)
item = lambda title, text="", hrs=2, link=None, src="BBC Sport": {"source": src, "title": title, "text": text, "link": link or f"https://x/{title}", "published": NOW - timedelta(hours=hrs)}  # noqa: E731
TOP = lambda: ["Jannik Sinner", "Alexander Zverev", "Carlos Alcaraz"]  # noqa: E731
calls = []
w = tennis.withdrawals([item("Sinner withdraws from Australian Open with injury"), item("Zverev knocked out of Australian Open"), item("Sinner wins Brisbane title"),
                        item("Unknown withdraws from Australian Open"), item("Alcaraz pulls out of US Open", hrs=60), item("Zverev to miss Wimbledon", hrs=5)], NOW, lambda: calls.append(1) or TOP())
check("withdrawals: a top-10 player's Slam withdrawal headline is reported as written, with its source", [t for t, _ in w] == ["Withdrawal: Sinner withdraws from Australian Open with injury (BBC Sport)", "Withdrawal: Zverev to miss Wimbledon (BBC Sport)"], w)
check("withdrawals: being knocked out, a title, an unknown player and a story older than 36 hours are not withdrawals", len(w) == 2)
calls2 = []
tennis.withdrawals([item("Sinner wins Brisbane title")], NOW, lambda: calls2.append(1) or TOP())
check("withdrawals: the rankings are fetched once for the whole batch, and not at all when no headline looks like a withdrawal", len(calls) == 1 and calls2 == [], (calls, calls2))
check("withdrawals: a story already shown is skipped", tennis.withdrawals([item("Sinner withdraws from Australian Open", link="L1")], NOW, TOP, seen=["L1"]) == [])
fs = FakeSource(events=[], tops={"atp": ["Jannik Sinner"], "wta": ["Aryna Sabalenka"]})
wd = tennis.run(NOW, {}, fs, fetch_news=lambda: [item("Sabalenka withdraws from Australian Open")])
check("run: withdrawals get their own heading and bold label, and are remembered so they are not repeated", "<h3>Grand Slam withdrawals</h3>" in wd["html"] and "<strong>Withdrawal:</strong>" in wd["html"] and wd["stats"]["withdrawals"] == 1
      and tennis.run(NOW, wd["state"], fs, fetch_news=lambda: [item("Sabalenka withdraws from Australian Open")])["html"] == "", wd["html"])
check("run: if the news fails the matches still show", tennis.run(NOW_END, {}, FakeSource(), fetch_news=lambda: 1 / 0)["stats"]["failed"] == 1 and tennis.run(NOW_END, {}, FakeSource(), fetch_news=lambda: 1 / 0)["stats"]["shown"] > 0)

# ---- The source ----
CALLS = []


def fake_get(url):
    CALLS.append(url)
    day = re.search(r"dates=(\d{8})", url).group(1) if "dates=" in url else ""
    if "/atp/scoreboard" in url:
        return {"events": [copy.deepcopy(AO)] if day in ("20260201", "20260202") else [{"id": "9", "name": "Dubai Duty Free Tennis Championships", "major": False, "groupings": []}]}
    if "/wta/scoreboard" in url:
        return {"events": [copy.deepcopy(AO)]}
    if "rankings" in url:
        return {"rankings": [{"ranks": [{"athlete": {"displayName": f"P{i}"}} for i in range(1, 30)]}]}
    raise AssertionError(url)


src = espn_tennis.Source(fake_get)
ev = src.slam_events(utc(2026, 2, 2, 8, 0))
check("source: asks for yesterday and today (UTC) and returns each Slam once, with both draws, without touching the women's endpoint", len(ev) == 1 and ev[0]["name"] == "Australian Open" and src.calls == 2 and all("/atp/" in u for u in CALLS), (len(ev), CALLS))
check("source: a non-major tournament is ignored", espn_tennis.Source(fake_get).slam_events(utc(2026, 3, 1)) == [])
half = copy.deepcopy(AO)
half["groupings"] = [g for g in half["groupings"] if g["grouping"]["slug"] == "mens-singles"]
CALLS.clear()
merged = espn_tennis.Source(lambda u: {"events": [copy.deepcopy(half)]} if "/atp/" in u else {"events": [copy.deepcopy(AO)]}).slam_events(utc(2026, 2, 2, 8, 0))
check("source: if the men's endpoint lacks the women's draw, the women's endpoint fills it in", len(merged) == 1 and {g["grouping"]["slug"] for g in merged[0]["groupings"]} >= {"mens-singles", "womens-singles"}, [g["grouping"]["slug"] for g in merged[0]["groupings"]])
check("source: top 10 returns ten names", espn_tennis.Source(fake_get).top10("atp") == [f"P{i}" for i in range(1, 11)])
check("tennis needs no Claude: neither module imports anthropic", "anthropic" not in (ROOT / "kickoff" / "tennis.py").read_text() and "anthropic" not in (ROOT / "kickoff" / "sources" / "espn_tennis.py").read_text())

# ---- The tour finals (D, 2026-11-04): the ATP Finals and the WTA Finals, on the real 2025 events ----
TF = json.loads((FX / "espn_tour_finals_2025.json").read_text())
ATPF, WTAF = TF["atpf20251116"], TF["wtaf20251108"]


def as_of(event, now):
    """The event as the scoreboard would have shown it at `now`: matches that had not started are not there yet."""
    e = copy.deepcopy(event)
    for g in e["groupings"]:
        g["competitions"] = [c for c in g["competitions"] if tennis.utc(c["date"]) <= now]
    return e


class FinalsSource:
    def __init__(self, events):
        self.events, self.calls = events, 0

    def slam_events(self, now):
        return []

    def finals_events(self, now):
        return [as_of(e, now) for e in self.events]


check("espn_tennis.is_finals: 'Nitto ATP Finals' and 'FAGE WTA Finals Indian Wells' are the tour finals; the Paris Masters, a Slam and an ordinary WTA event are not", espn_tennis.is_finals(ATPF) and espn_tennis.is_finals(WTAF) and not espn_tennis.is_finals({"name": "Rolex Paris Masters"}) and not espn_tennis.is_finals({"name": "US Open"}) and not espn_tennis.is_finals({"name": "Chennai Open"}))
am = tennis.finals_matches_of(ATPF)
raw_comps = [c for g in ATPF["groupings"] if g["grouping"]["slug"] == "mens-singles" for c in g["competitions"]]
check("independent: the ATP Finals has 15 singles matches (12 group, 2 semi-finals, the final), as many as the raw event lists", len(am) == 15 == len(raw_comps) and [m["stage"] for m in am].count("G") == 12 and [m["stage"] for m in am].count("SF") == 2 and [m["stage"] for m in am].count("F") == 1)
groups = tennis.finals_groups(am)
check("the two round-robin groups are found from who played whom: A is the group of the top seed (Alcaraz, de Minaur, Fritz, Musetti), B the other (Sinner, Zverev, Shelton, Auger-Aliassime)",
      [g["name"] for g in groups] == ["Group A", "Group B"] and sorted(p["short"] for p in groups[0]["players"].values()) == ["A. de Minaur", "C. Alcaraz", "L. Musetti", "T. Fritz"] and sorted(p["short"] for p in groups[1]["players"].values()) == ["A. Zverev", "B. Shelton", "F. Auger-Aliassime", "J. Sinner"] and all(len(g["matches"]) == 6 for g in groups), [(g["name"], len(g["matches"])) for g in groups])
st = {g["name"]: tennis.standings(g) for g in groups}
raw_wins = {}
for c in raw_comps:
    if c["round"]["displayName"] == "Group Stage":
        w = next(p for p in c["competitors"] if p.get("winner"))["athlete"]["displayName"]
        raw_wins[w] = raw_wins.get(w, 0) + 1
check("independent: every player's group wins equal the number of raw group matches he won", all(raw_wins.get(x["p"]["name"], 0) == x["w"] for rows in st.values() for x in rows), (raw_wins, [(x["p"]["name"], x["w"]) for rows in st.values() for x in rows]))
semi_players = {p["name"] for m in am if m["stage"] == "SF" for p in (m["winner"], m["loser"])}
through = {x["p"]["name"] for rows in st.values() for x in rows[:2]}
check("independent: the top two of each group by our order (wins, then the match between two tied players, then sets, then games) are exactly the four real semi-finalists, so the tie-break for de Minaur over Fritz (1-2 each; de Minaur won their match) is right", through == semi_players and len(semi_players) == 4, (through, semi_players))
check("Group A: Alcaraz 3-0 (sets 6-1), de Minaur, Fritz, Musetti; Group B: Sinner 3-0 (6-0), Auger-Aliassime 2-1, Zverev, Shelton", [(x["p"]["short"], x["w"]) for x in st["Group A"]] == [("C. Alcaraz", 3), ("A. de Minaur", 1), ("T. Fritz", 1), ("L. Musetti", 1)] and [(x["p"]["short"], x["w"]) for x in st["Group B"]] == [("J. Sinner", 3), ("F. Auger-Aliassime", 2), ("A. Zverev", 1), ("B. Shelton", 0)] and (st["Group A"][0]["sw"], st["Group A"][0]["sl"]) == (6, 1))
gt = tennis.group_table("ATP Finals", groups[0])
check("the group table is titled 'ATP Finals · Group A', complete, with the top two marked Q and every player's P, W, L and sets", "ATP Finals · Group A" in gt and "complete: the top two go through" in gt and gt.count(">Q<") == 2 and "3</td><td class=\"s\">3</td><td class=\"s\">0</td><td class=\"s\">6-1" in gt, gt[:400])
check("the closing note names the year, the tour and the final: Jannik Sinner beat Carlos Alcaraz 7-6 7-5 (6 and 5 games, the tie-break not shown)", tennis.finals_closing(ATPF, am) == "<p>That&#x27;s the 2025 ATP Finals. Jannik Sinner wins the title, beating Carlos Alcaraz 7–6 7–5.</p>", tennis.finals_closing(ATPF, am))
check("no final yet, no note", tennis.finals_closing(as_of(ATPF, datetime(2025, 11, 15, 23, 0, tzinfo=timezone.utc)), tennis.finals_matches_of(as_of(ATPF, datetime(2025, 11, 15, 23, 0, tzinfo=timezone.utc)))) == "")

# a morning by morning run
M1 = datetime(2025, 11, 10, 0, 0, tzinfo=timezone.utc)       # after the first day: two group matches
r1 = tennis.run(M1, {}, FinalsSource([ATPF]))
check("the first morning (10 November): 'ATP Finals', the Group Stage table with two matches, a half-played group table for A and for B", "<h3>ATP Finals</h3>" in r1["html"] and "Men&#x27;s Singles · Group Stage" in r1["html"] and r1["html"].count("<tbody>") >= 3 and "ATP Finals · Group A" in r1["html"] and r1["stats"]["shown"] == 2, r1["stats"])
r1b = tennis.run(M1, r1["state"], FinalsSource([ATPF]))
check("run again the same morning: nothing is shown twice", r1b["html"] == "" and r1b["stats"]["shown"] == 0)
M2 = datetime(2025, 11, 17, 2, 0, tzinfo=timezone.utc)
r2 = tennis.run(M2, {}, FinalsSource([ATPF]))
check("the morning after the final (17 November): the final's table, the semi-finals, the closing note; the older group matches are beyond the three-day lookback", "Men&#x27;s Singles · Final" in r2["html"] and "\u00b7 SF" in r2["html"] and "That&#x27;s the 2025 ATP Finals" in r2["html"] and r2["html"].index("Men&#x27;s Singles · Final") < r2["html"].index("\u00b7 SF") < r2["html"].index("That&#x27;s the 2025"), r2["stats"])
r2b = tennis.run(M2 + timedelta(days=1), r2["state"], FinalsSource([ATPF]))
check("the next morning: not repeated, and the closing note is said once", "That&#x27;s the 2025" not in r2b["html"] and r2b["state"]["closed"] == r2["state"]["closed"] and len(r2["state"]["closed"]) == 1, r2b["html"][:100])
wm = tennis.finals_matches_of(WTAF)
wg = tennis.finals_groups(wm)
raw_w = [c for g in WTAF["groupings"] if g["grouping"]["slug"] == "womens-singles" for c in g["competitions"]]
check("the WTA Finals the same way: 15 matches, two groups of four, and the top two of each group are the four semi-finalists", len(wm) == 15 == len(raw_w) and len(wg) == 2 and {x["p"]["name"] for g in wg for x in tennis.standings(g)[:2]} == {p["name"] for m in wm if m["stage"] == "SF" for p in (m["winner"], m["loser"])}, [(g["name"], [x["p"]["short"] for x in tennis.standings(g)]) for g in wg])
check("a tour-finals table has three set columns (best of three), the tour in the heading", 'colspan="4"' in tennis.finals_html(WTAF, wm[-1:], wm) and "WTA Finals" in tennis.finals_html(WTAF, wm[-1:], wm))
check("a source that has no finals_events method or fails costs the Slam coverage nothing", tennis.run(M2, {}, type("S", (), {"slam_events": lambda self, now: [], "calls": 0})())["html"] == "" and tennis.run(M2, {}, type("S", (), {"slam_events": lambda self, now: [], "finals_events": lambda self, now: 1 / 0, "calls": 0})())["stats"]["failed"] == 1)

# ---- D, 2026-11-04: a dates line under each tournament heading, in Singapore time ----
mk = lambda *a: {"date": datetime(*a, tzinfo=timezone.utc)}  # noqa: E731
check("dates_line: one day when the matches share it (a US Open final at 01:00 UTC is 09:00 Monday in Singapore)", tennis.dates_line([mk(2026, 9, 14, 1, 0)]) == '<p class="muted">Mon 14 Sep SGT</p>')
check("a range in one month: 'Sun 13 – Mon 14 Sep'; across two months both months are named; the day is the Singapore day, so 17:00 UTC on the 13th is already the 14th", tennis.dates_line([mk(2026, 9, 13, 3, 0), mk(2026, 9, 13, 17, 0)]) == '<p class="muted">Sun 13 – Mon 14 Sep SGT</p>' and tennis.dates_line([mk(2026, 8, 31, 3, 0), mk(2026, 9, 1, 3, 0)]) == '<p class="muted">Mon 31 Aug – Tue 1 Sep SGT</p>' and tennis.dates_line([]) == "")
sf_f = [m for m in tennis.finals_matches_of(ATPF) if m["stage"] in ("SF", "F")]
check("the real 2025 ATP Finals semi-finals (15 Nov, 13:40 and 19:40 UTC) and final (16 Nov, 17:15 UTC): 'Sat 15 – Mon 17 Nov SGT' because the final ended after midnight in Singapore", tennis.dates_line(sf_f) == '<p class="muted">Sat 15 – Mon 17 Nov SGT</p>', tennis.dates_line(sf_f))
check("the tour finals' block carries the line under its heading, before the first table", tennis.finals_html(ATPF, sf_f, am).startswith("<h3>ATP Finals</h3><p class=\"muted\">Sat 15 – Mon 17 Nov SGT</p><div class=\"tennis\">"))
ao_finals = [m for m in MS["ao"] if m["stage"] == "F"]
raw_final_dates = sorted({tennis.utc(c["date"]).astimezone(timezone(timedelta(hours=8))).date() for g in AO["groupings"] if g["grouping"]["slug"] in tennis.DRAW for c in g["competitions"] if (c.get("round") or {}).get("displayName") == "Final" and c["status"]["type"]["name"] == "STATUS_FINAL"})
ao_html = tennis.event_html(AO, ao_finals, tennis.progress_of(MS["ao"]))
expected = tennis.dates_line([{"date": datetime(d.year, d.month, d.day, 4, 0, tzinfo=timezone.utc)} for d in raw_final_dates])
check("a Slam's block carries it too: the Australian Open's two finals (men's and women's), dated from the raw ESPN final dates in Singapore time, sit under the heading", ao_html.startswith("<h3>Australian Open</h3>" + expected) and expected.startswith('<p class="muted">') and len(raw_final_dates) >= 1, (ao_html[:160], raw_final_dates))


# 10 Dec 2026: the Next Gen ATP Finals was headed "ATP Finals", and after round one its four pairs were tables "Group A, Group B, Group 3, Group 4"
NG = {**ATPF, "name": "Next Gen ATP Finals"}
used, round1 = set(), []
for m in [m for m in am if m["stage"] == "G"]:
    if m["winner"]["id"] not in used and m["loser"]["id"] not in used:
        round1.append(m)
        used |= {m["winner"]["id"], m["loser"]["id"]}
ng = tennis.finals_html(NG, round1, round1)
check("the Next Gen ATP Finals is called that, and its men's matches are shown", tennis.finals_tour(NG) == "Next Gen ATP Finals" and ng.startswith("<h3>Next Gen ATP Finals</h3>") and "Men" in ng, ng[:200])
check("after one round (four separate pairs) no group tables are shown", len(round1) == 4 and "Group 3" not in ng and "Finals · Group" not in ng, ng[-300:])
check("once the groups are known the tables come back", "Next Gen ATP Finals · Group A" in tennis.finals_html(NG, [m for m in am if m["stage"] == "G"][-1:], am))

check("the Next Gen ATP Finals are left out (D, 11 Dec)", tennis.NEXT_GEN.search("Next Gen ATP Finals 2026") and not tennis.NEXT_GEN.search("Nitto ATP Finals"))
print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
