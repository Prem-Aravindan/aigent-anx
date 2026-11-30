"""Turn supported English temperature questions into validated scenarios."""

import re

from pydantic import ValidationError

from pilot0.contracts import Scenario

SMALL = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split(),
    range(20),
))
TENS = dict(zip(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(),
    range(20, 100, 10),
))
UNITS = "|".join(list(SMALL)[1:10])
BASIC = rf"(?:(?:{'|'.join(TENS)})(?:[ -](?:{UNITS}))?|{'|'.join(SMALL)})"
NUMBER = rf"(?<![\w.])(?:[-+]?\d+(?:[.,]\d+)?|(?:(?:minus|negative) )?(?:one hundred(?: (?:and )?{BASIC})?|{BASIC}))"
THRESHOLD = re.compile(rf"(?P<value>{NUMBER})\s*(?:°\s*c\b|degrees?\s+(?:celsius|c)\b|celsius\b)")
DURATION = re.compile(rf"(?P<value>{NUMBER}|\ba[n]?)\s*(?P<unit>hours?|hrs?|minutes?|mins?)\b")
IMPLICIT_HOUR = re.compile(r"\b(?:next|coming) hour\b")
HALF_HOUR = re.compile(r"\bhalf an hour\b")
ROOM = re.compile(
    r"\broom(?:\s+id\s*[:=]?\s*|:\s*|\s+(?=[a-z0-9]+[-_]))"
    r"([a-z0-9][a-z0-9_-]{0,63})(?![\w-])"
)
COMPARISON = re.compile(r"\b(?:above|over|exceed\w*|cross\w*|threshold|hotter)\b")


class PromptError(ValueError):
    """A question needs clarification before ANX can start a run."""


def number(value):
    if value in ("a", "an"):
        return 1
    if re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?", value):
        return float(value.replace(",", "."))
    words = value.replace("-", " ").split()
    sign = -1 if words[0] in ("minus", "negative") else 1
    if sign < 0:
        words = words[1:]
    hundred = 0
    if words[:2] == ["one", "hundred"]:
        hundred = 100
        words = words[2:]
    return sign * (hundred + sum(TENS.get(word, SMALL.get(word, 0)) for word in words))


def scenario_from_prompt(prompt):
    text = " ".join(prompt.lower().replace("−", "-").split())
    if not COMPARISON.search(text):
        raise PromptError("I can check whether a room will exceed a temperature. Try the room temperature example below.")

    temperatures = list(THRESHOLD.finditer(text))
    if len(temperatures) != 1:
        raise PromptError("Include one threshold in degrees Celsius, such as 25 °C.")

    # Treat the article in “half an hour” as part of the half-hour expression.
    duration_text, half_hours = HALF_HOUR.subn(" ", text)
    minutes = [
        number(match["value"]) * (60 if match["unit"].startswith("h") else 1)
        for match in DURATION.finditer(duration_text)
    ]
    minutes.extend([30] * half_hours)
    minutes.extend(60 for _ in IMPLICIT_HOUR.finditer(text))
    if len(minutes) != 1:
        raise PromptError("Include one forecast period, such as the next hour or the next 45 minutes.")

    rooms = ROOM.findall(text)
    if len(set(rooms)) > 1:
        raise PromptError("Ask about one room per scenario.")
    room = rooms[0] if rooms else "demo-room"
    try:
        return Scenario(room_id=room, horizon_minutes=minutes[0], threshold_c=number(temperatures[0]["value"]))
    except ValidationError as exc:
        if exc.errors()[0]["loc"] == ("horizon_minutes",):
            raise PromptError("Choose a forecast period from 15 to 120 minutes, in 15-minute steps.") from exc
        raise PromptError("Choose a temperature threshold between −80 and 100 °C.") from exc
