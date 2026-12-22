def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

def get_performance_color(value, thresholds):
    high = thresholds.get("high", 67)
    medium = thresholds.get("medium", 34)
    if value >= high:
        return "#FFD700"
    elif value >= medium:
        return "#F08030"
    return "#4a90d9"

def format_aav(usd):
    if usd >= 1e6:
        return f"${usd / 1e6:.2f}".rstrip("0").rstrip(".") + "M"
    return f"${usd / 1e3:.0f}K"

def contract_expiry_year(end_season):
    return int(end_season[:4]) + 1
