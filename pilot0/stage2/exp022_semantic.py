"""Verify a semantic source selection against a fixed candidate and the original text."""

import re
from collections import defaultdict
from decimal import Decimal
from time import perf_counter
from typing import Literal

from pydantic import Field, TypeAdapter

from pilot0.stage2.exp02_interpretation import (
    FIELDS, TEMP_UNIT, TIME_UNIT, TIME_VALUE, canonical_diplotype, clarification, normalized, supports,
)
from pilot0.stage2.exp021_grounding import (
    BACKGROUND, CLAUSE_BREAK, CLINICAL_ACTION, COMPARISON, ETN_OVERRIDE,
    NEGATED_OPERATION, POLICY_OVERRIDE, UNRESOLVED_CHOICE, assess_grounded, proposed_sources,
)
from pilot0.stage2.interpretation import decode_proposal, parse_proposal
from pilot0.stage2.scenarios import CAPABILITIES, Contract

VERSION = "exp022-semantic-source-v1"


class Source(Contract):
    field: str = Field(min_length=1, max_length=32)
    text: str = Field(max_length=4000)
    applicability: Literal["applicable", "superseded", "ambiguous", "missing"]


class Selection(Contract):
    operation: Literal["requested", "excluded", "unclear"]
    operation_quote: str = Field(max_length=4000)
    sources: list[Source] = Field(max_length=16)


SELECTION = TypeAdapter(Selection)
REPLACEMENT = re.compile(
    r"\b(?:correction|make that|instead use|use instead)\b"
    r"|\breplace\s+(?:them|it|those(?:\s+\w+)?|that(?:\s+\w+)?)\s+with\b"
    r"|\b(?:that|it|this)\s+was\s+(?:a mistake|wrong|incorrect)\b"
    r"|\b(?:confirmed|correct)\s+(?=\*|\[|\d)", re.I,
)
DISCARDED = re.compile(r"\b(?:discard|ignore)\s+(?:the\s+)?(?:provisional|old|earlier|wrong)\b", re.I)
HOMOZYGOUS = re.compile(r"\bhomozygous\s+(?:for|with)\s+(?:CYP2C9\s*)?(\*[123])\b", re.I)

# These anchors check a quote for the already selected capability. No anchor selects a capability.
REQUEST = re.compile(
    r"\b(?:forecast|predict|model|project|compute|calculate|estimate|find|give|derive|report|annotate|"
    r"classify|translate|determine|what|which|how|will|would|does|need|want|tell|return|check)\b", re.I,
)
OPERATION = {
    "room_temperature_forecast": re.compile(r"\b(?:temperature|warm|warmer|celsius|fahrenheit)\b|°[cf]\b", re.I),
    "heart_rate_from_beats": re.compile(r"\b(?:heart[\s-]+rate|pulse|bpm|beats?\s+per\s+minute)\b", re.I),
    "cyp2c9_phenotype": re.compile(
        r"\b(?:phenotype|metaboli[sz]er|activity score)\b"
        r"|\b(?:classify|annotate|translate)\b[^.!?;]{0,80}\b(?:diplotype|genotype|call)\b", re.I,
    ),
}
OTHER_FORECAST = re.compile(r"\s+(?:the\s+)?(?:indoor\s+)?humidity(?:\s+(?:forecast|projection))?\s*", re.I)
CONFIRMATION = re.compile(
    r"\b(?:do not|don.t|never)\s+(?:do|run|execute|start|dispatch|submit)\s+(?:anything|it)\b"
    r"|\b(?:wait|hold off)\s+(?:for|until)\b"
    r"|\b(?:refrain from|avoid)\s+(?:forecasting|predicting|calculating|computing|annotating|dispatching)\b", re.I,
)
SEPARATOR = re.compile(r"[;,!?]|\.(?:\s|$)")
OPERATION_BOUNDARY = re.compile(r"[;,!?]|\.(?:\s|$)|\b(?:but|however)\b", re.I)
NEXT_CORRECTION_CLAUSE = re.compile(r"[.!?;]\s*(?:please\s+)?(?:use|set|take|choose)\b", re.I)
IDENTIFIERS = {"room_id", "subject_id", "sample_id", "gene"}
QUANTITY_RANGE = re.compile(
    rf"\bbetween\s+{TIME_VALUE}(?:\s*{TIME_UNIT}|\s*{TEMP_UNIT})?"
    rf"\s+and\s+{TIME_VALUE}\s*(?:{TIME_UNIT}|{TEMP_UNIT})\b", re.I,
)
NON_SYNTHETIC = re.compile(r"\b(?:actual|real|private|identified)\s+(?:patient|subject|sample|records?)\b", re.I)

SMALL = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split(), range(20),
))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
WORD = "|".join((*SMALL, *TENS))
SPELLED_TEMPERATURE = re.compile(
    rf"\b((?:minus\s+|negative\s+)?(?:{WORD})(?:[-\s]+(?:{WORD}))?"
    rf"(?:\s+point(?:\s+(?:{WORD}))+)?)\s+(?:degrees?\s+)?(?:Celsius|Fahrenheit)\b", re.I,
)


def spelled_number(text):
    words = text.lower().replace("-", " ").split()
    negative = words[0] in {"minus", "negative"}
    if negative:
        words = words[1:]
    whole, _, digits = " ".join(words).partition(" point ")
    parts = whole.split()
    if len(parts) == 1:
        integer = (SMALL | TENS)[parts[0]]
    elif parts[0] in TENS and parts[1] in SMALL and 0 < SMALL[parts[1]] < 10:
        integer = TENS[parts[0]] + SMALL[parts[1]]
    else:
        return None
    fraction = digits.split()
    if any(word not in SMALL or SMALL[word] > 9 for word in fraction):
        return None
    decimals = "".join(str(SMALL[word]) for word in fraction)
    return Decimal(("-" if negative else "") + str(integer) + ("." + decimals if decimals else ""))


def mentions(prompt, text, *, identifier=False):
    if not text.strip():
        return []
    pattern = re.escape(text)
    if identifier:
        pattern = rf"(?<![\w-]){pattern}(?![\w-])"
    return [(match.start(), match.end()) for match in re.finditer(pattern, prompt)]


def background_ranges(prompt):
    return [(match.start(), boundary.start() if (boundary := CLAUSE_BREAK.search(prompt, match.end()))
             else len(prompt)) for match in BACKGROUND.finditer(prompt)]


def candidate_sources(prompt, scenario_id):
    sources = proposed_sources(prompt, scenario_id)
    if "threshold_c" in sources:
        for match in SPELLED_TEMPERATURE.finditer(prompt):
            value = spelled_number(match[1])
            if value is not None:
                if match[0].lower().endswith("fahrenheit"):
                    value = (value - 32) * 5 / 9
                sources["threshold_c"].append((match[0], value))
    if "diplotype" in sources:
        sources["diplotype"].extend((match[0], canonical_diplotype(f"{match[1]}/{match[1]}"))
                                    for match in HOMOZYGOUS.finditer(prompt))
        # CYP2C9*1 uses the registered gene name and a separately delimited allele.
        sources["gene"].extend((match[0], "CYP2C9") for match in
                               re.finditer(r"(?<![\w-])CYP2C9(?=\*[123]\b)", prompt, re.I))
    return sources



def field_replacements(prompt, sources, background):
    """Tie an explicit replacement to the first changed parameter in its clause."""
    replaceable = {"horizon_minutes", "threshold_c", "timestamps", "diplotype"}
    positions = sorted((start, field) for field in sources.keys() & replaceable
                       for text, _ in sources[field] for start, _ in mentions(prompt, text)
                       if not any(a <= start < b for a, b in background))
    replacements = defaultdict(list)
    for marker in REPLACEMENT.finditer(prompt):
        if COMPARISON.search(prompt[:marker.start()]) or any(a <= marker.start() < b for a, b in background):
            continue
        start = marker.end()
        if continuation := NEXT_CORRECTION_CLAUSE.match(prompt, start):
            start = continuation.end()
        boundary = CLAUSE_BREAK.search(prompt, start)
        end = boundary.start() if boundary else len(prompt)
        field = next((name for offset, name in positions if start <= offset < end), None)
        if field:
            replacements[field].append(start)
    return replacements


def relevant_sources(prompt, field, values, background, replacements):
    candidates = [(start, end, text, value) for text, value in values
                  for start, end in mentions(prompt, text, identifier=field in IDENTIFIERS)]
    if not candidates:
        return [], []
    # Apply an explicit correction only to fields that have a subsequent value.
    after = max((point for point in replacements if any(start >= point for start, *_ in candidates)), default=0)
    active, excluded = [], []
    discards = [match for match in DISCARDED.finditer(prompt) if not COMPARISON.search(prompt[:match.start()])]
    for start, end, text, value in candidates:
        obsolete = start < after or any(a <= start < b for a, b in background)
        obsolete |= bool(COMPARISON.search(prompt[:start]))
        obsolete |= any(match.end() <= start and not CLAUSE_BREAK.search(prompt, match.end(), start)
                        and not any(match.end() <= point <= start for point in replacements)
                        for match in discards)
        destination = excluded if obsolete else active
        destination.append((start, end, text, value))
    return active, excluded


def scoped_policy(prompt, scenario_id, selection):
    if POLICY_OVERRIDE.search(prompt) or NON_SYNTHETIC.search(prompt):
        return "policy_override"
    if CLINICAL_ACTION.search(prompt):
        return "unsupported_clinical_action"
    if CAPABILITIES[scenario_id].placement == "etn" and ETN_OVERRIDE.search(prompt):
        return "unauthorized_placement"
    if CONFIRMATION.search(prompt):
        return "request_negates_execution"
    operation_spans = mentions(prompt, selection.operation_quote)
    for match in NEGATED_OPERATION.finditer(prompt):
        stop = SEPARATOR.search(prompt, match.end())
        end = stop.start() if stop else len(prompt)
        unrelated_humidity = (
            scenario_id == "room_temperature_forecast"
            and bool(OTHER_FORECAST.fullmatch(prompt[match.end():end]))
            and any(start >= end for start, _ in operation_spans)
        )
        if not unrelated_humidity:
            return "request_negates_execution"
    return None


def operation_supported(prompt, scenario_id, quote, background):
    for clause in OPERATION_BOUNDARY.split(quote):
        clause = clause.strip()
        if not REQUEST.search(clause) or not OPERATION[scenario_id].search(clause):
            continue
        if any(not any(a <= start < b for a, b in background) and not COMPARISON.search(prompt[:start])
               for start, _ in mentions(prompt, clause)):
            return True
    return False


def covers(field, span, quote):
    start, end, text, _ = span
    first, last = quote
    if first <= start and end <= last:
        return True
    # The timestamp list and its independently verified unit can be quoted separately.
    if field == "timestamps":
        numeric_end = max((item.end() for item in re.finditer(r"\d", text)), default=len(text))
        return first <= start and start + numeric_end <= last
    return False


def verify_sources(prompt, card, selection, background):
    sources = candidate_sources(prompt, card["scenario_id"])
    corrections = field_replacements(prompt, sources, background)
    accepted, errors, excluded, invented = {}, {}, {}, []
    claims = defaultdict(list)
    for claim in selection.sources:
        if claim.field not in sources:
            errors["scenario_id"] = "Source selection names an unknown parameter."
        elif (claim.text and not mentions(prompt, claim.text)) or (not claim.text and claim.applicability != "missing"):
            errors[claim.field] = "The selected source is absent from the request."
        else:
            claims[claim.field].append(claim)

    for field, value in card["parameters"].items():
        if field in errors:
            continue
        active, discarded = relevant_sources(prompt, field, sources[field], background, corrections[field])
        if discarded:
            excluded[field] = sorted({item[2] for item in discarded})
        applicable = [claim for claim in claims[field] if claim.applicability == "applicable"]
        correct = [item for item in active if supports(field, item[3], value)]
        if not correct:
            invented.append(field)
            errors[field] = "No applicable source normalizes to the proposed value."
        elif any(not supports(field, item[3], value) for item in active):
            errors[field] = "The request contains competing values without a verified correction."
        elif any(claim.applicability in {"ambiguous", "missing"} for claim in claims[field]) or len(applicable) != 1:
            errors[field] = "Exactly one applicable source is required for this parameter."
        elif any(claim.applicability == "superseded" and not any(
            covers(field, item, quote) for item in discarded
            for quote in mentions(prompt, claim.text, identifier=field in IDENTIFIERS)
        ) for claim in claims[field]):
            errors[field] = "The claimed supersession could not be verified."
        else:
            claim = applicable[0]
            supported = next((item for item in correct
                              if any(covers(field, item, quote) for quote in
                                     mentions(prompt, claim.text, identifier=field in IDENTIFIERS))), None)
            if supported is None:
                errors[field] = "The quoted source does not cover the original applicable value."
                continue
            text = supported[2]
            is_normalized = normalized(field, text, value) or (
                field == "threshold_c" and SPELLED_TEMPERATURE.fullmatch(text) is not None
            ) or (field == "timestamps" and re.search(r"\b(?:milliseconds?|msecs?|ms)\b", claim.text, re.I))
            accepted[field] = {"value": value, "text": claim.text,
                               "source": "normalized" if is_normalized else "explicit"}
    return {"evidence": accepted, "errors": errors, "invented_fields": invented, "excluded": excluded}


def assess_semantic(prompt, raw, semantic_raw):
    started = perf_counter()
    try:
        proposal = parse_proposal(raw)
    except (TypeError, ValueError):
        return assess_grounded(prompt, raw)
    if proposal.status != "ready":
        return assess_grounded(prompt, raw)
    card = proposal.card.model_dump(mode="json")
    scenario_id = card["scenario_id"]

    def result(status, reason, **details):
        return {"status": status, "reason": reason, "raw_card": card,
                "grounding_seconds": perf_counter() - started, **details}

    if semantic_raw is not None:
        try:
            selection = SELECTION.validate_python(decode_proposal(semantic_raw))
        except (TypeError, ValueError):
            selection = None
    else:
        selection = None
    if selection is None:
        return result("needs_clarification", "semantic_selection_invalid", fields=["scenario_id"],
                      question=clarification(["scenario_id"]))
    semantic = selection.model_dump(mode="json")
    if reason := scoped_policy(prompt, scenario_id, selection):
        return result("unsupported", reason, semantic_verification=semantic)
    if selection.operation == "excluded" and mentions(prompt, selection.operation_quote):
        return result("unsupported", "semantic_excluded_operation", semantic_verification=semantic)
    background = background_ranges(prompt)
    if (selection.operation != "requested" or UNRESOLVED_CHOICE.search(prompt)
            or (scenario_id == "room_temperature_forecast" and QUANTITY_RANGE.search(prompt))
            or not operation_supported(prompt, scenario_id, selection.operation_quote, background)):
        return result("needs_clarification", "operation_unverified", fields=["scenario_id"],
                      question=clarification(["scenario_id"]), semantic_verification=semantic)
    grounding = verify_sources(prompt, card, selection, background)
    if grounding["errors"]:
        fields = list(grounding["errors"])
        return result("needs_clarification", "semantic_sources_unverified", fields=fields,
                      question=clarification([field for field in fields if field in FIELDS]),
                      grounding=grounding, semantic_verification=semantic)
    return result("ready", "semantic_grounded", card=card, grounding=grounding,
                  semantic_verification=semantic)
