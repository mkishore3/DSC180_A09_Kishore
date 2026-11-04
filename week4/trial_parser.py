# Extract First Number from JSON (Strict) -- the trial's parser, exactly as the app ran it.
# experiment.py imports it and calls it on every answer. It can also be
# imported on its own and run over answers recorded in results.jsonl.
import json


def extract_first_number(content):
    """First numeric value in the first JSON object that parses. No fallback."""
    any_failed = False
    for candidate in _scan_json_objects(content):
        data = _parse_json_object(candidate)
        if data is None:
            any_failed = True
            continue
        number = _find_first_number(data)
        if number is not None:
            return number
    if any_failed:
        return 'PARSER_ERROR: response contained JSON-like content that could not be parsed'
    return None


def _find_first_number(value):
    """Depth first: arrays in order, objects in key order. Booleans are ints to
    isinstance but are not numbers here, and a found 0 is still a hit."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        for item in value:
            found = _find_first_number(item)
            if found is not None:
                return found
    if isinstance(value, dict):
        for item in value.values():
            found = _find_first_number(item)
            if found is not None:
                return found
    return None


def _reject_constant(name):
    """NaN and Infinity are not JSON. json.loads accepts them by default."""
    raise ValueError('not valid JSON: ' + name)


def _scan_json_objects(text):
    """Every balanced top-level {...} region, in order."""
    found = []
    depth = 0
    start = -1
    in_string = False
    escaped = False
    for index, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == '{':
            if depth == 0:
                start = index
            depth += 1
        elif char == '}':
            if depth == 0:
                continue
            depth -= 1
            if depth == 0 and start >= 0:
                found.append(text[start:index + 1])
                start = -1
    return found


def _contains_non_finite(value):
    """NaN/Infinity are rejected even after repair: json_repair's own parser
    accepts them as real floats regardless of json.loads' parse_constant."""
    if isinstance(value, float):
        return value != value or value in (float('inf'), float('-inf'))
    if isinstance(value, dict):
        return any(_contains_non_finite(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_non_finite(v) for v in value)
    return False


def _parse_json_object(candidate):
    """Strict parse first; on failure, repair broken syntax only -- never
    completion, since a truncated response never produces a brace-balanced
    candidate in the first place. Returns the parsed dict, or None if even
    repair could not produce one."""
    try:
        parsed = json.loads(candidate, parse_constant=_reject_constant)
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        pass

    try:
        from json_repair import repair_json
        repaired = repair_json(candidate, return_objects=True)
    except Exception:
        return None

    if not isinstance(repaired, dict) or _contains_non_finite(repaired):
        return None
    return repaired
