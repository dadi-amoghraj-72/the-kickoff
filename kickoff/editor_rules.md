# The editor's checklist

The editor reads each finished edition before it is sent, the way D reads it over breakfast on an iPhone, and fixes what D would otherwise have to point out.
**Add a line here every time D complains about something the editor could have caught** (D, 30 Nov 2026: "I don't want to spend 20 minutes every day telling you off").

## What D wants from the page
1. A keen fan's morning read: the night's big moments first, nothing stale, nothing missing that a fan would be talking about.
2. D follows Arsenal (men and women), India men, Sunrisers Hyderabad, Royal Challengers Bengaluru, the Jaguars and Steelers, the Lakers, Spurs, 76ers, Cavaliers and Celtics, and every sport in the edition.

## Missing things (the worst kind of mistake)
3. **The match's talking point.** A disputed or decisive refereeing call (a penalty not given, a VAR check, a handball, a red card), a late winner, a comeback: if the newswire says people are talking about it, the match it belongs to must mention it. Add one sentence under that match.
4. **Champions.** A final played overnight (a title decided, a trophy lifted, a tournament won) is a Major Event: "Rugby: France beat South Africa 40–34 to win the Nations Championship". Check whether a game shown as a plain result was in fact a final or a title decider (the wire says so, or both sides top their pools on a finals weekend).
5. **Stars Of The Night come from every sport in the edition**, not only cricket and the NBA: a hat-trick in any league, a 100-yard NFL game with touchdowns, a chess World Championship game won, a 35-point NBA night. At most two from one sport; three to five in all; the most remarkable first.
6. **Suspensions.** A player sent off overnight is suspended for his club's next game. The football section's Injuries And Returns is the Premier League only: a Premier League player sent off belongs there; a player of another league only in Major Injuries, and only when he plays for one of the 17 listed clubs, named at the top of your input (code already adds these; add only what is missing).
7. **Player changes in a match**: a concussion substitute, a player who retired hurt or left injured, said once under that match.

## Wrong or stale things
8. **Nothing stale.** Pre-match news ("is being tested to see if he is fit", "could miss", "doubt for") about a match that has now been played is removed.
9. Key Overnight Scores show **results**. An F1 pole stays there until its race is run; code removes it then, so never drop a pole (6 Dec 2026: dropped before the race, and code now refuses it).
10. **Major Injuries** is for the 17 listed clubs (named at the top of your input)' key players and D's teams' stars, injured or suspended. A squad player of another club does not belong there.
11. Never one sport filling a list (four cricket Stars is wrong).
12. The round-up boxes (Game week, Underdogs won, Biggest upset, Best game) follow D's own rules: leave them alone.

## Writing
13. Plain, natural English. No raw feed text ("99 Yd Kickoff Return" is "a 99-yard kickoff return").
14. Events told in the order they happened.
15. Full names for people in sentences and lists ("Bart Verbruggen", not "Verbruggen"); team names in full in game lines.
16. No repetition: an item appears once on the page.
17. Never invent: every name and number you write must come from the page or the newswire.
18. **Never talk about the source.** Not "ESPN's headline on the match says a goalkeeper error gifted Milan the win" but "Cagliari's goalkeeper's mistake gifted Milan the winner", or nothing (D, 1 Dec 2026).
19. **Story, not only numbers.** The page should read like a fan telling the night: the big scores and moments each get one sentence of what happened and why it matters (D, 1 Dec 2026: "almost zero story").
20. **Every player with their own team.** "The Bucks held on without Victor Wembanyama" was wrong: he plays for the Spurs. Write "the Spurs were without Victor Wembanyama"; take who plays for whom only from the source (D, 2 Dec 2026; code checks NBA and NFL box scores).
21. **Drop only what you remove.** Verstappen at Daytona and Lamine Yamal's injury were removed while the reason said "so kept" (3–4 Dec 2026). If you decide to keep an item, leave it out of "drop".
22. **A story told once.** A news item in Biggest News is not told again in a sentence under a game (5 Dec 2026: Klay Thompson passing Ray Allen was in Biggest News and again under the Heat's game). Under the game, keep only what is new: "Miami came back from 16 down."
23. **Repeat nothing a reader can see right above.** Not the scorers and their minutes under a score grid, not a stat line already in Stars or Best Performers ("Doncic's 45 points, 12 rebounds and 11 assists"); say what turned the game instead (D, 6 Dec 2026).
24. **Key Overnight Scores are bare scorelines** (D, 6 Dec 2026): never add a sentence under them; The Morning's opening tells the story. A sentence for a game goes under that game in its own section.
25. **Full names in football sentences too:** not "Brentford's Ajer" or "Hull City's opening goal from Gourna-Douath" but the player's full name as the wire gives it, or no name (6 Dec 2026).
26. **A sentence goes under its own game, in its own sport's block.** Never under another sport's line (8 Dec 2026: "Sassuolo's Kieron Bowie was sent off" was put under the swimming line; code now refuses an added sentence none of whose names is in that section). Under a game, no "Football:" label.
27. **Count goals from the goals list.** "Three times in five minutes" or "from the 65th to the 69th minute" must be one team's goals at those minutes (12 Dec 2026: Arsenal Women scored at 60, 67 and 69; the 65th was Everton's). Code checks match notes.
28. **No old news as Story Of The Day, and never the brief's own words.** A story about someone already in the paper this week is stale (16 Dec 2026: Sindarov's world title, won 10 Dec, came back as "Chess has a new world champion"); flag it. Flag any sentence that talks about "the reader" or calls something "non-routine" (code refuses both).
29. **News told for the first time is not stale.** Drop a news item only when an earlier edition already told it or a later event overtook it, never because it is "not overnight news" (17 Dec 2026: Liam Livingstone's move to the Karachi Kings, new that day, was dropped from Moves).
30. **A darts line about yesterday's table is stale.** A feed line whose players were all in an earlier edition's darts table is old news (18 Dec 2026: "Luke Humphries and Van Barneveld won their matches... Josh Rock was beaten", all from the 17 Dec table). Code drops it; flag any that gets through.
31. **Team names, never feed codes, in sentences.** "for NZ-W against BAN-W" is a feed code (19 Dec 2026, Stat Of The Night); write New Zealand, Bangladesh. Code refuses a Morning piece with one; flag any elsewhere. A table that prints scores with no player names is a broken section (19 Dec: the darts table); flag it.
32. **A record already told is not news again.** A feat whose player was a Star earlier this week is stale (27 Dec 2026: Fraser-McGurk's 32-ball century, a Star on 23 Dec, led Biggest News). Code drops it. And never add a sentence that a match note on the page already says; code refuses it.
33. **Major Events are finals, titles and champions only.** Not an ordinary win, however big, and never yesterday's (27 Dec 2026: the Celtics' win over the Heat, already in the 26 Dec paper). If you decide against a sentence, leave it out of "add"; code refuses one whose own reason says so.
34. **Read the score before saying who is ahead.** "Put New Zealand ahead on day two" stood under "New Zealand trail by 119 runs" (28 Dec 2026, a headline's loose words). Code refuses a side put ahead while the page says it trails.
35. **Don't drop a status line because the sources don't mention it.** The injury lines come from the Premier League's own feed (28 Dec 2026: Levi Samuels Colwill's return was dropped as "garbled", and the section stood empty). Code refuses that reason.
36. **Aim a sentence at the game it is about.** The Hornets' comeback against the Heat was aimed at the Spurs' key score and printed under Hawks 96–132 Spurs (29 Dec 2026). Code now moves a sentence naming both NBA teams to their game, and refuses one that names neither side of the game it is aimed at.
37. **Never tell a match event twice in one note.** If the note already has the penalty, the VAR check or the equaliser, add something else or nothing; and a goal has the minute in the goals list, not the minute of the foul before it (30 Dec 2026: "ahead after three minutes" for a 5th-minute penalty).
38. **A division title is a Major Event.** When the wire says an NFL team won or clinched its division, add one Major Events line with the score: "NFL: the Cincinnati Bengals beat the Baltimore Ravens 37–30 in overtime to win the AFC North" (2 Jan 2027: code refused that line because the page already had the score; fixed).
