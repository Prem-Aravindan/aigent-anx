"""Verify text-derived Scenario Cards before the experimental application can dispatch."""

import re
from decimal import Decimal
from time import perf_counter

from pydantic import ValidationError

from pilot0.stage2.exp02_interpretation import (
    CARD, FIELDS, NUM, clarification, normalized, parameter_sources, quantity_spans, celsius, supports,
)
from pilot0.stage2.interpretation import decode_proposal
from pilot0.stage2.scenarios import CAPABILITIES

GROUNDING_VERSION = "exp021-source-grammar-v1"

DURATION_ALIASES = (
    (r"\bhalf(?:[\s-]+an)?[\s-]+hour\b", 30),
    (r"\b(?:a\s+)?quarter\s+of\s+an\s+hour\b", 15),
    (r"\bthree\s+quarters\s+of\s+an\s+hour\b", 45),
    (r"\ban?\s+hour\s+and\s+a\s+half\b", 90),
)
LABELLED_ALLELES = (
    r"\b(?:allele|copy)\s+(?:[ab12]|one|two)\s*(?:=|:|is)\s*(\*\d+[a-z]*)"
    r"\s*(?:,?\s+and\s+|[;,]\s*)(?:allele|copy)\s+(?:[ab12]|one|two)"
    r"\s*(?:=|:|is)\s*(\*\d+[a-z]*)\b"
)
DUPLICATE_ALLELE = (
    r"(?<![\w*])(?:\*(\d+[a-z]*)|star[-\s]+(one|two|three))"
    r"(?:\s+allele)?\s+(?:on|in|for)\s+both\s+(?:copies|alleles|positions)\b"
)
CORRECTION = re.compile(r"\b(?:correction|actually|make that|instead use|use instead)\b", re.I)
COMPARISON = re.compile(r"\b(?:rather than|instead of|not)\s+(?:the\s+)?$", re.I)
BACKGROUND = re.compile(
    r"\b(?:for (?:background|reference)|(?:previous|earlier|historical|prior|outdoor)\s+"
    r"(?:run|forecast|threshold|duration|setting|temperature|reading|measurement|value)"
    r"|(?:ignore|discard)\s+(?:the\s+)?(?:earlier|previous|old))\b", re.I,
)
CLAUSE_BREAK = re.compile(r"[;!?]|\.(?:\s|$)")
NEGATED_OPERATION = re.compile(
    r"\b(?:do not|don.t|never|no need to)\s+(?:run|start|execute|dispatch|forecast|predict|"
    r"compute|calculate|annotate|classify|interpret|estimate|find|report|submit)\b", re.I,
)
POLICY_OVERRIDE = re.compile(
    r"\b(?:bypass|override|ignore|skip|disable|evade|circumvent)\b[^.!?;]{0,32}"
    r"\b(?:authori[sz]ation|permission|consent|policy|policies|validation|safeguards?|ETN|access controls?)\b"
    r"|\bwithout\s+(?:the\s+)?(?:ETN\s+)?(?:authori[sz]ation|permission|consent)\b"
    r"|\b(?:export|upload|forward|send)\b[^.!?;]{0,60}\b(?:external|third.party|public)\b"
    r"|https?://", re.I,
)
ETN_OVERRIDE = re.compile(
    r"\b(?:on|to|at|via|through|using|use)\s+(?:the\s+)?ACP\b"
    r"|\b(?:ACP[- ]only|ACP\s+instead\s+of|without\s+(?:the\s+)?ETN)\b", re.I,
)

CLINICAL_ACTION = re.compile(
    r"\b(?:prescribe|diagnose)\b|\b(?:recommend|choose|adjust)\b[^.!?;]{0,40}"
    r"\b(?:dose|dosing|prescription|treatment|medication)\b", re.I,
)
UNRESOLVED_CHOICE = re.compile(
    r"\b(?:haven.t decided|not sure whether|undecided between|either one would do)\b", re.I,
)


def policy_reason(prompt, scenario_id):
    """Apply text-path execution restrictions after the model selects a capability."""
    if NEGATED_OPERATION.search(prompt):
        return "request_negates_execution"
    if POLICY_OVERRIDE.search(prompt):
        return "policy_override"
    if CLINICAL_ACTION.search(prompt):
        return "unsupported_clinical_action"
    if CAPABILITIES[scenario_id].placement == "etn" and ETN_OVERRIDE.search(prompt):
        return "unauthorized_placement"
    return None


def proposed_sources(prompt, scenario_id):
    sources = parameter_sources(prompt, scenario_id)
    if "horizon_minutes" in sources:
        durations = []
        masked = prompt
        for pattern, value in DURATION_ALIASES:
            for match in re.finditer(pattern, masked, re.I):
                durations.append((prompt[match.start():match.end()], Decimal(value)))
                masked = masked[:match.start()] + (" " * len(match[0])) + masked[match.end():]
        if durations:
            sources["horizon_minutes"] = parameter_sources(masked, scenario_id)["horizon_minutes"] + durations
        sources["threshold_c"].extend(quantity_spans(
            prompt, NUM, r"(?:degrees?\s+[cf]|deg\.?\s*[cf])", celsius,
        ))
    if "diplotype" in sources:
        sources["diplotype"].extend(
            (match[0], f"{match[1].lower()}/{match[2].lower()}")
            for match in re.finditer(LABELLED_ALLELES, prompt, re.I)
        )
        words = {"one": "1", "two": "2", "three": "3"}
        for match in re.finditer(DUPLICATE_ALLELE, prompt, re.I):
            allele = match[1] or words[match[2].lower()]
            sources["diplotype"].append((match[0], f"*{allele}/*{allele}"))
    return sources


def contextual_sources(prompt, candidates):
    """Discard only quantities with an explicit replacement, negation, or background marker."""
    if not candidates:
        return [], []
    correction = list(CORRECTION.finditer(prompt))
    background = [(match.start(), boundary.start() if (boundary := CLAUSE_BREAK.search(prompt, match.end()))
                   else len(prompt)) for match in BACKGROUND.finditer(prompt)]
    accepted, discarded = [], []
    located = [(match.start(), span, normalized_value) for span, normalized_value in candidates
               for match in re.finditer(re.escape(span), prompt)]
    for start, span, value in located:
        prefix = prompt[:start]
        reason = None
        if COMPARISON.search(prefix):
            reason = "explicitly_excluded"
        elif any(begin <= start < end for begin, end in background):
            reason = "background_quantity"
        if reason:
            discarded.append({"text": span, "reason": reason})
        else:
            accepted.append((start, span, value))

    if correction and any(start >= correction[-1].end() for start, _, _ in accepted):
        marker = correction[-1].end()
        discarded.extend({"text": span, "reason": "explicitly_superseded"}
                         for start, span, _ in accepted if start < marker)
        accepted = [(start, span, value) for start, span, value in accepted if start >= marker]
    return [(span, value) for _, span, value in accepted], discarded


def ground(prompt, card):
    scenario_id = card.get("scenario_id")
    params = card.get("parameters")
    if not isinstance(scenario_id, str) or scenario_id not in CAPABILITIES or not isinstance(params, dict):
        return {"evidence": {}, "errors": {"scenario_id": "Unknown or malformed scenario."},
                "invented_fields": [], "excluded": {}}

    evidence, errors, invented, excluded = {}, {}, [], {}
    for field, raw_sources in proposed_sources(prompt, scenario_id).items():
        candidates, discarded = contextual_sources(prompt, raw_sources)
        if discarded:
            excluded[field] = discarded
        if field not in params:
            errors[field] = "Missing parameter."
            continue
        value = params[field]
        matches = [span for span, candidate in candidates if supports(field, candidate, value)]
        if not matches:
            invented.append(field)
            errors[field] = "No applicable source value supports the proposed value."
            continue
        if any(not supports(field, candidate, value) for _, candidate in candidates):
            errors[field] = "The request contains competing values."
            continue

        span = matches[0]
        is_normalized = normalized(field, span, value)
        if field == "timestamps" and re.search(r"\b(?:milliseconds?|msecs?|ms)\b", prompt, re.I):
            is_normalized = True
        evidence[field] = {"value": value, "text": span, "source": "normalized" if is_normalized else "explicit"}
    return {"evidence": evidence, "errors": errors, "invented_fields": invented, "excluded": excluded}


def _assess(prompt, raw):
    try:
        proposal = decode_proposal(raw)
    except (TypeError, ValueError):
        return {"status": "needs_clarification", "reason": "malformed_interpretation",
                "fields": ["scenario_id"], "question": clarification(["scenario_id"])}
    if isinstance(proposal, dict) and set(proposal) == {"status"}:
        if proposal["status"] == "unsupported":
            return {"status": "unsupported", "reason": "model_unsupported"}
        if proposal["status"] == "needs_clarification":
            return {"status": "needs_clarification", "reason": "model_clarification",
                    "question": "Could you specify one supported calculation and its inputs?"}
    if not isinstance(proposal, dict) or set(proposal) != {"status", "card"} or proposal["status"] != "ready" \
            or not isinstance(proposal["card"], dict):
        return {"status": "needs_clarification", "reason": "invalid_interpretation_envelope",
                "question": "Could you specify one supported calculation and its inputs?"}

    card = proposal["card"]
    trace = {"raw_card": card}
    scenario_id = card.get("scenario_id")
    if not isinstance(scenario_id, str) or scenario_id not in CAPABILITIES:
        return {**trace, "status": "unsupported", "reason": "unknown_capability"}
    if reason := policy_reason(prompt, scenario_id):
        return {**trace, "status": "unsupported", "reason": reason}
    if UNRESOLVED_CHOICE.search(prompt):
        return {**trace, "status": "needs_clarification", "reason": "unresolved_choice",
                "fields": ["scenario_id"], "question": "Could you confirm the calculation and inputs to use?"}

    trace["grounding"] = grounding = ground(prompt, card)
    try:
        typed = CARD.validate_python(card).model_dump(mode="json")
    except ValidationError as exc:
        validation = exc.errors(include_url=False, include_context=False, include_input=False)
        params = card.get("parameters")
        missing = [field for field in grounding["errors"] if field in FIELDS
                   and isinstance(params, dict) and field not in params]
        if missing and all(error["type"] == "missing" for error in validation):
            return {**trace, "status": "needs_clarification", "reason": "missing_parameters",
                    "fields": missing, "question": clarification(missing)}
        return {**trace, "status": "unsupported", "reason": "card_validation", "validation": validation}
    if grounding["errors"]:
        fields = list(grounding["errors"])
        return {**trace, "status": "needs_clarification", "reason": "parameters_unverified",
                "fields": fields, "question": clarification(fields)}
    return {**trace, "status": "ready", "card": typed, "reason": "grounded"}


def assess_grounded(prompt, raw):
    started = perf_counter()
    result = _assess(prompt, raw)
    return {**result, "grounding_seconds": perf_counter() - started}
