"""Formatting and parsing of playtime in minutes."""
import re


def duration(minutes):
    """'3 min', '2 h', '2 h 05 min', never broken across two lines"""
    hours, rest = divmod(round(minutes), 60)
    if not hours:
        return f"{rest}\u00a0min"
    return f"{hours}\u00a0h" + (f"\u00a0{rest:02d}\u00a0min" if rest else "")


def progress(added, total):
    """'1.6 of 8 min', and '25 min of 1 h 36 min' for longer sessions"""
    if total < 60:
        return f"{added:.1f} of {duration(total)}"
    return f"{duration(int(added))} of {duration(total)}"


def parse_target(text):
    """'2500' -> 2500, '90m' -> 90, '12h' -> 720, '50h30m' -> 3030"""
    text = text.strip().lower().replace(" ", "")
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m(?:in)?)?", text)
    if m and (m.group(1) or m.group(2)):
        return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)
    if text.isdigit():
        return int(text)
    raise ValueError(f"Can't parse target '{text}' (examples: 1020, 17h, 50h30m)")
