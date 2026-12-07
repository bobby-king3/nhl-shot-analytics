from dashboard.utils.styling import hex_to_rgb

TEAM_COLORS = {
    "ANA": ("#FC4C02", "#B09862"), "BOS": ("#FFB81C", "#000000"),
    "BUF": ("#FCB514", "#002654"), "CAR": ("#CC0000", "#000000"),
    "CBJ": ("#CE1126", "#002654"), "CGY": ("#C8102E", "#F1BE48"),
    "CHI": ("#CF0A2C", "#000000"), "COL": ("#236192", "#6F263D"),
    "DAL": ("#006847", "#8F8F8C"), "DET": ("#CE1126", "#FFFFFF"),
    "EDM": ("#FF4C00", "#041E42"), "FLA": ("#C8102E", "#041E42"),
    "LAK": ("#A2AAAD", "#111111"), "MIN": ("#A6192E", "#154734"),
    "MTL": ("#AF1E2D", "#192168"), "NJD": ("#CE1126", "#000000"),
    "NSH": ("#FFB81C", "#041E42"), "NYI": ("#00539B", "#F47D30"),
    "NYR": ("#0038A8", "#CE1126"), "OTT": ("#C8102E", "#C69214"),
    "PHI": ("#F74902", "#000000"), "PIT": ("#FCB514", "#000000"),
    "SEA": ("#99D9D9", "#001628"), "SJS": ("#006D75", "#EA7200"),
    "STL": ("#FCB514", "#002F87"), "TBL": ("#1B5299", "#002868"),
    "TOR": ("#2D7DD2", "#003E7E"), "UTA": ("#69B3E7", "#010101"),
    "VAN": ("#00843D", "#00205B"), "VGK": ("#B4975A", "#333F42"),
    "WSH": ("#C8102E", "#041E42"), "WPG": ("#004C97", "#041E42"),
}

DEFAULT_COLORS = ("#C8102E", "#1A1A2E")

TEAM_NAMES = {
    "ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres",
    "CAR": "Carolina Hurricanes", "CBJ": "Columbus Blue Jackets", "CGY": "Calgary Flames",
    "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "DAL": "Dallas Stars",
    "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers",
    "LAK": "Los Angeles Kings", "MIN": "Minnesota Wild", "MTL": "Montréal Canadiens",
    "NJD": "New Jersey Devils", "NSH": "Nashville Predators", "NYI": "New York Islanders",
    "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers",
    "PIT": "Pittsburgh Penguins", "SEA": "Seattle Kraken", "SJS": "San Jose Sharks",
    "STL": "St. Louis Blues", "TBL": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs",
    "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights",
    "WSH": "Washington Capitals", "WPG": "Winnipeg Jets",
}

COUNTRY_FLAGS = {
    "CAN": "🇨🇦", "USA": "🇺🇸", "SWE": "🇸🇪", "FIN": "🇫🇮",
    "RUS": "🇷🇺", "CZE": "🇨🇿", "SVK": "🇸🇰", "DEU": "🇩🇪",
    "AUT": "🇦🇹", "SUI": "🇨🇭", "LVA": "🇱🇻", "BLR": "🇧🇾",
    "DNK": "🇩🇰", "NOR": "🇳🇴", "FRA": "🇫🇷", "CHE": "🇨🇭",
}

TWO_WORD_NICKNAMES = ("Blue Jackets", "Golden Knights", "Maple Leafs", "Red Wings")


def team_nickname(team_abbrev):
    name = TEAM_NAMES.get(team_abbrev, team_abbrev)
    for nickname in TWO_WORD_NICKNAMES:
        if name.endswith(nickname):
            return nickname
    return name.split()[-1]


def team_logo_url(team_abbrev):
    return f"https://assets.nhle.com/logos/nhl/svg/{team_abbrev}_light.svg"

NEUTRAL_COLOR = "#D0D4D8"


def _color_difference(color_a, color_b):
    (r1, g1, b1), (r2, g2, b2) = hex_to_rgb(color_a), hex_to_rgb(color_b)
    r_mean = (r1 + r2) / 2
    return (
        (2 + r_mean / 256) * (r1 - r2) ** 2
        + 4 * (g1 - g2) ** 2
        + (2 + (255 - r_mean) / 256) * (b1 - b2) ** 2
    ) ** 0.5


def _brightness(color):
    r, g, b = hex_to_rgb(color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def matchup_colors(away_team, home_team):
    away_color = TEAM_COLORS.get(away_team, DEFAULT_COLORS)[0]
    home_primary, home_secondary = TEAM_COLORS.get(home_team, DEFAULT_COLORS)
    if _color_difference(away_color, home_primary) >= 120:
        return away_color, home_primary
    if _brightness(home_secondary) >= 60 and _color_difference(away_color, home_secondary) >= 120:
        return away_color, home_secondary
    return away_color, NEUTRAL_COLOR
