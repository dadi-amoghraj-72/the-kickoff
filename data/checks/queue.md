# Change queue

Agreed changes, built on change days only: **Wednesday and Friday** (first seen in the Thursday and Saturday editions). The 7:15 morning check builds the top items on those mornings. Each item: replay passes, every RECOVERED line read, tests, SPEC, merge. When an item is done, move it to "Done" with its commit.

## Next (Wednesday 30 Dec)
4. **Arsenal big-game preview** (D said yes, 11 Dec). Before Arsenal's league games against a top-six side or a rival, and all their Champions League knockout games: a short block in the Arsenal section on the morning of the game (or the morning before, if the game is before 7am SGT). It gives both sides' place and points, their last five results, the kick-off in SGT, and one Claude sentence on what is at stake (checked like every note). Plain without Claude. First real test: Manchester United at Arsenal, Mon 21 Dec 12:30am SGT, so the preview runs in the 20 Dec edition.
7. **A short wrap for a big event that ends** (D, 12 Dec: Sindarov's title was a scoreline in four places and no prose; repeating a final the next day is fine). The morning after a world championship, Slam, Cup or major final: two or three checked sentences in that event's block on how it was won. Example: "Sindarov won games 5 and 6 back to back, lost game 11, won game 12 on his 21st birthday, and drew game 13 to take the title." These must come from our own match table and the reports, checked like every note.
9. **No repeated sentence in a note** (13 and 14 Dec): the editor's added sentence said again what the report sentence had just said ("lengthy VAR checks" twice in Man City 3–3 Chelsea; the disputed second penalty twice in Arsenal 4–1 Bournemouth). An added sentence that shares its main fact with a sentence already in the note is dropped.
10. **Darts prose leads with the story** (13 Dec): "Jack Drayton won his match while Kaya Baysal lost" when Beau Greaves had beaten James Wade [8] 3–0; the prose picks a seed out or a first first. (The retelling half is done: 18 Dec, 49a0865, a feed line naming only players from an earlier edition's table is dropped; that covers the 17 Dec Clayton repeat too.)
11. **Games still live at 6:15** (14 Dec: three NBA games "In progress", and the opening said "Celtics lead Nets 101–92 in the fourth quarter", stale by the time D reads). Since the build moved to 6:15, more games are live. The opening skips live scores (it may say "were playing at 6am"); Yesterday's Games keeps them. (Watch Tonight no longer picks a game under way: fixed 14 Dec.)

## Waiting for D
- (25 Dec) **The World Rapid and Blitz starts Sat 26 Dec in Istanbul** (to 30 Dec; Magnus Carlsen defends both titles). Around The Sporting World may carry news lines, but On Today lists only two-player matches, so it will not say it is on. Add a daily "World Rapid, day 1" line?
- (25 Dec) **Packers at Bears (8-6 v 11-3, Sat 2am, Christmas Day) was in Running Stories and the NFL's Key Games but not in On Today**, which lists only teams you follow and night games. Add the NFL's holiday games?
- (25 Dec) **A second case of weak Stars** (see 22 Dec): on a 15-game NBA night the only Star was Jake Fraser-McGurk's 35 off 11. Ishan Kishan's match-winning 82 and Jamal Murray's 39 points, 7 rebounds and 7 assists missed the bar. Always show at least three when Claude is off?
- (24 Dec) **Super Cups are not covered at all.** Lazio beat Inter 2–1 in the Italian Super Cup on Wed 23 Dec at 4am, and neither the 23 nor the 24 Dec paper has it. Add the Italian and Spanish Super Cups as results, with the winner named? It means two more ESPN feeds.
- (24 Dec) **The message's "Today" lists the first three games by time**, so Nuggets at Lakers (11am) and India v Sri Lanka (9:30pm, the page's own Watch Tonight) were left out. Always include the Watch Tonight pick?
- (23 Dec) **The code-written opening names three followed teams at most.** Four played, so the Cavaliers' 107–100 win over the Knicks was left out. Name all of them, or keep three?
- (22 Dec) **Stars Of The Night picked by code can be weak** (Dak Prescott, 181 yards in a defeat, ahead of Matthew Fisher's 4/48 that won a Test). The editor normally corrects it. When Claude is off, ask for 250 passing yards or a win before a quarterback is a Star?
- (22 Dec) **One test suite takes about 90 seconds** (test_daily) because it fetches live feeds one after another; every other suite takes about a second. Give it saved data, so every fix is checked in seconds?
- (21 Dec) **The Mac's cricket job runs at 6:40, after the 6:15 build**, so its scorecards never reach the held build. Today the BBL game (Perth Scorchers v Hobart Hurricanes) had a result line and a ⚠ "no scorecard", while the Mac had the card at 6:40. Move the Mac job to 6:00?
- (21 Dec) **Biggest News has no plain version.** When Claude can't be reached (today: the spending limit), the section is simply gone (24 Dec: Piero Hincapié's new long-term Arsenal contract was missing for the same reason: football news needs Claude too). Show the top two headlines as they are, with no Claude ranking, or leave it out as now?
- (21 Dec) **Stat Of The Night written by code repeats its number** ("48 pts Cooper Flagg (DAL): 48 pts, 8 ast, 3 stl"). Drop the figure from the line when it is the big number?
- (20 Dec) **Major Injuries shows two lines, ordered by first name**, so Waldemar Anton's straight red (violent conduct, Dortmund) was cut while Julian Ryerson's second yellow stayed. Put straight reds before second yellows, or show three?
- (20 Dec) **Editor sentences can name a player by surname alone** when its news source has no first name ("Barcola's challenge"; ESPN has Bradley Barcola on Liverpool's roster). Give the editor's full-name check the night's football rosters?
- (20 Dec) **Biggest News carried a BBC scorecard headline** ("Gill hits 172* & Kohli 107* as India beat SL - third ODI scorecard"), the same result as Stat, Stars and the cricket section. Leave scorecard headlines out of Biggest News?
- (19 Dec) **"Pollard" by surname in the opening**, from a headline with no full name. Should the opening name a person only when the facts give the full name (else leave them out)?
- (19 Dec) **The underdog reason was muddled** ("Cleveland is the underdog but has the better chance here"). Limit it to the two records and who is at home?
- (19 Dec) **A darts news line was padded** ("…, a result reported among the tournament's latest match outcomes"). Keep the plain headline when a rewrite adds no fact?
- (18 Dec) **Rodgers is still an always-listed quarterback** (nfl.MY_QBS: Trevor Lawrence and Aaron Rodgers). The Steelers went out on 6 Dec; keep Rodgers as a player you follow, or swap him for Josh Allen?
- (18 Dec) **The footer says "all sources answered" when one failed** (today: the top-30 ranking, SourceError). Same as the 12 Dec item below; it happened again.
- (17 Dec) **A rebuild loses fresh news the held build had.** The 6:15 page had Arsenal Women appointing Nick Cushing (BBC). The BBC feed dropped the item before the 6:36 rebuild, so your paper did not have it. Keep the held build's news items in a rebuild, or have the check compare the two pages' news before sending?
- (16 Dec; again 18 Dec, when the 6:15 page picked Bayern v Werder Bremen at 3:30am over the 76ers v Mavericks at 8am) **Watch Tonight on a day with two followed teams playing at 9am** picked a Thursday 4am League Cup tie (Liverpool v Bournemouth) over Spurs at Cavaliers and India v Sri Lanka. Prefer a game with a followed team, or a cricket game India plays, inside the next 24 hours?
- (16 Dec) **The NFL Monday night game** has no place for a story sentence (two-row table), so the Jaguars' sentence is still refused after queue item 3.
- (15 Dec) **Watch Tonight prefers a followed team's Monday Night Football** over a regular-season NBA game (it picked Wizards at Celtics over Steelers at Jaguars).
- (12 Dec) **Story Of The Day from a headline alone** is padded to two sentences ("The streak is over, which marks a notable moment"). Leave headline-only items out of the pool, or allow them one sentence?
- (12 Dec) **The footer's "all sources answered"** ignores a failed news feed (Chess.com 403). Say "1 feed failed", or leave it?
- (12 Dec) **On Today labels the NBA Cup final** as a final, so Watch Tonight needn't explain it.

## Done
- 25 Dec, fb8b503: item 6, finals day (the final leads the opening, is Watch Tonight, and is listed once). Claude's side of it is untried until the spending limit lifts.
- 25 Dec, fb8b503: item 5, the reading-time cap: 13 minutes, named in the run log only.
- 23 Dec, a8fb7a4: item 1, one home per item (a performance is in Stat, else Stars, else the NBA's Standouts; yesterday's Star and a finished result are not told again). It doesn't touch Claude's prose: the opening may still name something the page has lower down. This also covers the 15 Dec "Running Stories drop a past result" proposal.
- 23 Dec, a8fb7a4: item 8, a badminton or darts event that was on but showed nothing is named in the run log. Golf, tennis and the other majors are not covered.
- 18 Dec, 1c0d5ac: item 2, Key Overnight Scores on light days (a followed team's game clears the bar; a plain Champions League game comes last).
- 16 Dec, bd44259: item 3, a sentence aimed at a Key Overnight Score goes under that game in its own section (football grid, NBA game note row).
- 11 Dec: GitHub actions bumped (checkout@v5, setup-python@v6); Next Gen ATP Finals left out (D said no); the saved log keeps no article text.
- 11 Dec, 2ad5a7b: change 4 (narrowed false-alarm rules, true catches kept as tests); Contract tag; "Back in contention" once.
- 7 Dec, 6dd197a: plain fallbacks, replay log, gate, silent rebuilds.
