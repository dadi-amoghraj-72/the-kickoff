"""The great rivalries (D, 6 Dec 2026: "Arsenal v Spurs is one of the biggest rivalries in football history and it was not talked about").
One fixed list. A game between a pair below starting within the next 36 hours gets a Running Stories line in The Morning Brief and a Rivalry Pick
in Our Picks. Names are ESPN's display names."""
from datetime import timedelta

RIVALRIES = [
    ("North London derby", "Arsenal", "Tottenham Hotspur"),
    ("Merseyside derby", "Liverpool", "Everton"),
    ("Manchester derby", "Manchester City", "Manchester United"),
    ("North West derby", "Liverpool", "Manchester United"),
    ("El Clásico", "Barcelona", "Real Madrid"),
    ("Madrid derby", "Real Madrid", "Atlético Madrid"),
    ("Derby della Madonnina", "AC Milan", "Internazionale"),
    ("Derby d'Italia", "Juventus", "Internazionale"),
    ("Derby della Capitale", "AS Roma", "Lazio"),
    ("Der Klassiker", "Bayern Munich", "Borussia Dortmund"),
    ("Le Classique", "Paris Saint-Germain", "Marseille"),
    ("Celtics v Lakers", "Boston Celtics", "Los Angeles Lakers"),
    ("Battle of LA", "Los Angeles Lakers", "LA Clippers"),
    ("Knicks v Celtics", "New York Knicks", "Boston Celtics"),
    ("76ers v Celtics", "Philadelphia 76ers", "Boston Celtics"),
    ("Packers v Bears", "Green Bay Packers", "Chicago Bears"),
    ("Cowboys v Eagles", "Dallas Cowboys", "Philadelphia Eagles"),
    ("Chiefs v Raiders", "Kansas City Chiefs", "Las Vegas Raiders"),
]
WINDOW = timedelta(hours=36)


def rivalry(home, away):
    """The rivalry's name when these two meet, else None."""
    pair = {home, away}
    return next((name for name, a, b in RIVALRIES if {a, b} == pair), None)
