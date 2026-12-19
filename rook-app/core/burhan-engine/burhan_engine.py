"""burhan_engine -- Burhan's judgments as a library, for another app to call.

One entry point::

    import burhan_engine
    result = burhan_engine.judge(records, settings={"alpha": 0.05, "power": 0.8})

It takes records and settings and returns the judgments and the arithmetic behind every
number in them. No command line, no window, no file paths, no network: nothing here reads
or writes anything, so the caller owns storage, display and everything else.

The rules are the standalone tool's rules, unchanged: the same six honesty states, the
same two conventions (alpha and power) and no other threshold, never one series pooled
across platforms, a method that says "impossible with this data" rather than borrowing
strength, and a rate only when every part of it is in the same record.

See docs/engine-contract.md for the shape of the input and the output, and for what this
refuses to do.
"""
import re

import burhan_calc as C
import burhan_judge as J
import burhan_ratio as R
import burhan_store as ST

# The version of the rules, not of the caller. It is written here rather than imported
# from burhan.py, because that module pulls in the command line and the window and the
# engine must not need either; tests/test_engine.py asserts the two never drift apart.
VERSION = "1.1.1"

STATES = J.STATES
METRICS = {key: dict(spec) for key, spec in ST.DEFAULT_METRICS.items()}
RATIOS = sorted(R.RATIOS)
DEFAULT_SETTINGS = dict(ST.DEFAULT_SETTINGS)

MARK = "\x00"
# The judgments render a number as a link to its own arithmetic. The engine turns that
# link into a marker, so a caller gets the sentence as runs of text and numbers without
# any HTML and without a second copy of the rules.
LINK = re.compile(r'<a class="n" data-c="(c\d+)" href="#c\d+">.*?</a>')
PLAIN = re.compile(r'<a class="n" data-c="c\d+" href="#c\d+">(.*?)</a>')


class RecordError(ValueError):
    """A record this engine will not judge, named by its position and its field."""


# ------------------------------------------------------------------ input

def check_records(records):
    """Raise RecordError with a plain sentence if the input cannot be judged."""
    if records is None:
        raise RecordError("records is None: pass a list, or an empty list")
    if not isinstance(records, (list, tuple)):
        raise RecordError("records must be a list, not %s" % type(records).__name__)
    for index, record in enumerate(records):
        where = "record %d" % index
        if not isinstance(record, dict):
            raise RecordError("%s is not a dict" % where)
        date = record.get("date")
        if not isinstance(date, str) or not date.strip():
            raise RecordError("%s has no date; every record needs one, as YYYY-MM-DD" % where)
        values = record.get("values")
        if values is None:
            raise RecordError("%s has no values; a record with no numbers cannot be judged"
                              % where)
        if not isinstance(values, dict) or not values:
            raise RecordError("%s has no numbers in values" % where)
        for key, value in values.items():
            if not isinstance(key, str) or not key.strip():
                raise RecordError("%s has a metric name that is not a word" % where)
            if len(key) > 60:
                raise RecordError("%s has a metric name longer than 60 characters" % where)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RecordError("%s: %s is not a number (%r)" % (where, key, value))
            if value != value or value in (float("inf"), float("-inf")):
                raise RecordError("%s: %s is not a finite number (%r)" % (where, key, value))
    return True


def check_settings(settings):
    """alpha and power are the only conventions; everything else is a refusal."""
    out = dict(DEFAULT_SETTINGS)
    for key, value in (settings or {}).items():
        if key not in ("alpha", "power"):
            raise RecordError("unknown setting %r: the engine has alpha and power only, "
                              "and no other threshold" % key)
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise RecordError("setting %s must be a number between 0 and 1, not %r"
                              % (key, value))
        if not 0.0 < number < 1.0:
            raise RecordError("setting %s must be between 0 and 1, not %r" % (key, value))
        out[key] = number
    return out


def _store_from(records):
    """A store in memory: nothing is written, nothing is read from disk."""
    store = ST.Store(path="<memory>")
    store.doc["settings"] = dict(DEFAULT_SETTINGS)
    for record in records:
        store.add_row(str(record.get("date", "")).strip(),
                      str(record.get("platform") or "").strip(),
                      {key: float(value) for key, value in record["values"].items()},
                      source=str(record.get("source") or "from the calling app"),
                      note=str(record.get("note") or ""))
    return store


# ------------------------------------------------------------------ output

def _plain(text):
    """The same sentence as text, with each number standing on its own."""
    import html as _html
    return _html.unescape(PLAIN.sub(lambda m: m.group(1), str(text)))


def _segments(text):
    """A sentence as runs of text and numbers, so the caller can make each number open."""
    parts = []
    for piece in LINK.sub(lambda m: MARK + m.group(1) + MARK, str(text)).split(MARK):
        if not piece:
            continue
        if piece.startswith("c") and piece[1:].isdigit():
            parts.append({"calc": piece})
        else:
            parts.append({"text": piece})
    return parts


def _calc_dict(calc):
    return {
        "id": calc.id,
        "label": calc.label,
        "value": calc.value,
        "text": calc.with_unit(),
        "formula": calc.formula,
        "substituted": calc.substituted,
        "steps": [{"name": step[0], "expression": step[1], "value": step[2]}
                  for step in calc.steps],
        "inputs": [{"name": name, "value": value, "source": source}
                   for name, value, source in calc.inputs],
        "digits": calc.digits,
        "unit": calc.unit,
        "note": calc.note,
    }


def _judgment(title, judgment, book):
    return {
        "title": title,
        "state": judgment["state"],
        "state_label": judgment["state_label"],
        "headline": _plain(judgment["headline"]),
        "detail": _plain(judgment["detail"]),
        "detail_parts": _segments(judgment["detail"]),
        "headline_parts": _segments(judgment["headline"]),
        "what_would_change": judgment["what_would_change"],
        "caveats": list(judgment["caveats"]),
        "calc_ids": [calc_id for calc_id in judgment["calcs"] if calc_id in book._by_id],
    }


def judge(records, settings=None, metrics=None, ratios=True):
    """Every judgment these records support, with the arithmetic behind each number.

    records  a list of dicts: {"date": "2026-12-01", "platform": "tiktok",
             "values": {"reach": 1820, "likes": 38}}
    settings {"alpha": 0.05, "power": 0.8}; both are conventions and are printed on
             every card that used them. No other setting exists.
    metrics  an optional list of metric keys to judge; default: every metric the
             records contain, in the tool's registry order.
    ratios   False to skip the rates.

    Returns the dict described in docs/engine-contract.md. It never returns a number
    without the arithmetic that produced it, and it never raises for thin data: thin data
    is a judgment that says "impossible with this data".
    """
    check_records(records)
    conf = check_settings(settings)
    store = _store_from(records)
    book = C.Book(mode="html")
    result = {
        "engine_version": VERSION,
        "alpha": conf["alpha"],
        "power": conf["power"],
        "empty": not store.rows(),
        "metrics": [],
        "ratios": [],
        "calcs": [],
        "refusals": [],
    }
    if result["empty"]:
        result["refusals"].append("no records were given, so nothing is judged")
        return result

    wanted = list(metrics) if metrics else store.metrics_used()
    for key in wanted:
        if key not in store.metrics_used() and key not in ST.DEFAULT_METRICS:
            raise RecordError("no such metric: %r" % key)
        if not store.rows(key):
            result["refusals"].append("no record carries %s, so it is not judged" % key)
            continue
        entry = {"key": key, "label": store.label(key),
                 "unit": store.metric_info(key)["unit"], "groups": [], "comparisons": []}
        platforms = store.platforms(key)
        for platform in platforms:
            judged = J.judge_metric(store, key, book, conf["alpha"], conf["power"],
                                    platform)
            entry["groups"].append({
                "platform": platform,
                "label": store.label(key) + (" · %s" % platform if platform else ""),
                "records": judged["n"],
                "judgments": [_judgment(title, judgment, book)
                              for title, judgment in judged["judgments"]],
            })
        if len(platforms) > 1:
            base = platforms[0]
            for other in platforms[1:]:
                judgment = J.compare_platforms(store, key, other, base, book,
                                               conf["alpha"], conf["power"])
                entry["comparisons"].append(_judgment(
                    "Across platforms: %s against %s" % (other or "no platform",
                                                         base or "no platform"),
                    judgment, book))
        result["metrics"].append(entry)

    if ratios:
        for key, spec in R.RATIOS.items():
            if not store.rows(spec["den"]):
                result["refusals"].append(
                    "%s is not computed: no record carries %s" % (spec["label"], spec["den"]))
                continue
            judgment = J.ratio(store, key, book, conf["alpha"], conf["power"])
            result["ratios"].append({
                "key": key,
                "label": spec["label"],
                "formula": spec["formula"],
                "unit": spec["unit"],
                "judgment": _judgment("Ratio", judgment, book),
            })

    result["calcs"] = [_calc_dict(calc) for calc in book.calcs]
    return result


def metrics_in(records):
    """The metric keys these records carry, in the tool's registry order."""
    check_records(records)
    store = _store_from(records)
    used = store.metrics_used()
    ordered = [key for key in ST.DEFAULT_METRICS if key in used]
    return ordered + [key for key in used if key not in ordered]


def platforms_in(records, metric=None):
    """The platforms these records come from, as the engine will keep them apart."""
    check_records(records)
    store = _store_from(records)
    return store.platforms(metric) if metric else sorted(
        {str(record.get("platform") or "") for record in records})
