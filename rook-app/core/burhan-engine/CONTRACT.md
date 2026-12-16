# Burhan engine — the contract

Burhan judges numbers with mathematics and shows the arithmetic behind every figure. This
document is the interface another app (Rook) uses to get those judgments without the
Burhan window, the Burhan command line, or any file of Burhan's own.

One implementation, two surfaces: Rook calls this engine; the standalone tool calls the
same modules. Nothing here is a second copy of the mathematics.

```
import burhan_engine
result = burhan_engine.judge(records, settings={"alpha": 0.05, "power": 0.8})
```

Files needed (all standard-library Python, no packages):

```
burhan_engine.py     the entry point (this contract)
burhan_judge.py      the judgments
burhan_calc.py       the number and its arithmetic, held together
burhan_ratio.py      the rates
burhan_stats.py      mean, median, spread, intervals
burhan_trend.py      Mann-Kendall, Theil-Sen, Sen's interval, least squares, forecast
burhan_prob.py       the distributions
burhan_store.py      the metric registry and the records
```

Eight files, all standard-library Python. The engine does not import `burhan.py`: that
module is the command line and it pulls in the window, which Rook does not need. The
version of the rules is `burhan_engine.VERSION`, and a test in the Burhan repository fails
if it ever drifts from the tool's own version.

## 1. What it takes: records

A list of dicts. Nothing else is required, and nothing is read from disk.

```python
{"date": "2026-12-01",        # required, "YYYY-MM-DD"
 "platform": "tiktok",        # optional; "" or absent means "no platform"
 "values": {"reach": 1820,    # required; one or more metrics, numbers only
            "likes": 38,
            "saves": 9},
 "source": "from Rook",       # optional; where the numbers came from, kept in the record
 "note": "launch day"}        # optional; his own words
```

- A metric key is a short word or phrase (up to 60 characters). A key that is not one of
  the built-in metrics becomes a metric under that name, exactly as in the tool.
- Built-in metrics: `reach`, `views`, `likes`, `comments`, `shares`, `saves`, `followers`,
  `sessions`, `bookings`, `revenue`, `spend`. The registry is `burhan_engine.METRICS`;
  each entry has `label`, `unit` and `kind` (`count`, `money`, …).
- Records may come from more than one platform. They are kept apart (see §4).
- Order does not matter: records are put in date order by the engine.

## 2. What it takes: settings

```python
{"alpha": 0.05, "power": 0.8}
```

- `alpha` and `power` are the only two settings that exist, because they are the only two
  conventions a statistical judgment needs. Both are probabilities strictly between 0 and 1.
- They are printed on every judgment that used them (the caveats say so), so a reader can
  always see which conventions produced the verdict.
- Any other key is refused. There is no threshold to tune, and the engine will not accept
  one.

## 3. What it returns

```python
{
  "engine_version": "1.1.1",   # the rules' version, not the caller's
  "alpha": 0.05, "power": 0.8,
  "empty": False,              # True when no records were given
  "metrics": [                 # one entry per metric judged
    {"key": "reach", "label": "Reach", "unit": "",
     "groups": [               # one group per platform, never a pooled group
       {"platform": "tiktok",
        "label": "Reach · tiktok",
        "records": 12,
        "judgments": [ ... ]}],
     "comparisons": [ ... ]}   # only when more than one platform carries the metric
  ],
  "ratios": [                  # the rates this data can compute
    {"key": "save_rate", "label": "Save rate", "formula": "saves / reach",
     "unit": "%", "judgment": { ... }}],
  "calcs": [ ... ],            # every number produced, once, by id
  "refusals": ["Reach per follower is not computed: no record carries followers", ...]
}
```

A judgment:

```python
{"title": "Trend",
 "state": "decided",                     # one of the six states, see §5
 "state_label": "decided",
 "headline": "A direction the test can separate from noise.",
 "headline_parts": [{"text": "A direction ..."}],
 "detail": "Across 12 records, Mann-Kendall gives p = 0.0002 against alpha 0.05, ...",
 "detail_parts": [{"text": "Across "}, {"calc": "c6"}, {"text": " records, ..."}],
 "what_would_change": "One record at the other extreme ...",
 "caveats": ["alpha = 0.05. It is a level he chose, not a law ...", "The axis is ..."],
 "calc_ids": ["c6", "c11", "c17", ...]}
```

- `detail_parts` is the sentence split into runs of text and numbers. A run `{"calc": "c6"}`
  is a number: look it up in `calcs` and show its arithmetic when the reader asks. This is
  how Rook makes every figure clickable without parsing prose.
- `detail` is the same sentence as plain text, for search, logs or a screen reader.

A calculation:

```python
{"id": "c6",
 "label": "Records used",
 "value": 12.0,
 "text": "12",                 # the number as it is printed, unit included
 "formula": "count of records the card used",
 "substituted": "",            # the formula with his numbers in it, when it has any
 "steps": [{"name": "…", "expression": "…", "value": "…"}],
 "inputs": [{"name": "reach", "value": "1,820", "source": "2026-12-01 · tiktok"}],
 "digits": 0,
 "unit": "",
 "note": ""}
```

## 4. Rules it will not break

1. **Never one series across platforms.** A metric with records from two platforms gives
   two groups, each judged on its own records and its own count, plus a comparison card.
   There is no pooled trend, because a slope through a mixture is a trend of neither.
2. **Thin data is a verdict, not an error.** With three records the trend card says
   "impossible with this data" and prints the smallest p any arrangement could reach
   (`2/n!`). It never says "no trend" for data that could not have shown one.
3. **No invented thresholds.** The only numbers that are conventions are alpha and power,
   they are printed, and they can be changed. Nothing else decides anything.
4. **A rate only when every part of it is in the same record.** A missing part is counted
   and named in `refusals`; it is never treated as a zero.
5. **Rates are described, not inferred.** The top of a rate counts events and the bottom
   counts accounts, so no binomial or t interval is printed for it: the card gives the
   pooled figure, the two counts behind it, and the spread between his own records.
6. **A forecast is an interval, never a promise.** One step ahead, with the width it has.
7. **Every number on a card is a calc in `calcs`.** There are no bare figures in a
   sentence: `detail_parts` and `calcs` are the complete set.

## 5. The six states

| state | meaning |
|---|---|
| `measured` | a description of the data, no claim in it |
| `decided` | the test reaches the alpha printed on the card |
| `noise` | the difference is inside what the data's own spread allows |
| `impossible` | with this many records no test of this kind can reach that level, and the arithmetic that makes it impossible is on the card |
| `limit` | what this much data could detect, so the reader knows what it cannot |
| `forecast` | an interval for the next record, never a single number |

Rook should show the label as it is (`state_label`). Do not translate "impossible with
this data" into "no trend": they are different statements and only one is true.

## 6. What it refuses, and why

Raises `burhan_engine.RecordError` (a `ValueError`) with a plain sentence:

| refused | why |
|---|---|
| a record with no `date` | a number with no day cannot be placed in a series |
| a record with no `values`, or empty `values` | there is nothing to judge |
| a value that is not a number, is `True`/`False`, `NaN` or infinite | a judgment about a non-number would be fiction |
| a metric name that is empty or over 60 characters | it is a word or a short phrase, not a sentence |
| `records` that is not a list | the shape is the contract |
| a setting other than `alpha` and `power` | there is no threshold to tune; accepting one would be inventing a rule |
| `alpha` or `power` outside (0, 1) | they are probabilities |
| a `metrics=[...]` key that no record carries and that is not a built-in | a typo should be an error, not an empty card |

Never raises for thin data, missing platforms, or a rate whose parts are missing: those
are judgments and `refusals`.

## 7. What it never does

- No file is read or written, no path is needed, no network call is made.
- No storage, no scheduling, no display: Rook owns the records, the screens and the words
  around them.
- No rounding of its own beyond the digits each calc carries; `text` is what to show.
- No state kept between calls: the same records and settings always give the same answer.

## 8. Helpers

```python
burhan_engine.metrics_in(records)        # the metric keys, in registry order
burhan_engine.platforms_in(records)      # the platforms, as the engine keeps them apart
burhan_engine.METRICS                    # the registry: label, unit, kind
burhan_engine.RATIOS                     # the rate keys
burhan_engine.STATES                     # the six states
burhan_engine.DEFAULT_SETTINGS           # {"alpha": 0.05, "power": 0.8}
burhan_engine.VERSION                    # the rules' version
```

## 9. Worked example

```python
import burhan_engine

records = [
    {"date": "2026-12-01", "platform": "tiktok", "values": {"reach": 1800, "likes": 40}},
    {"date": "2026-12-02", "platform": "tiktok", "values": {"reach": 1890, "likes": 41}},
    {"date": "2026-12-03", "platform": "tiktok", "values": {"reach": 1980, "likes": 43}},
]
result = burhan_engine.judge(records, metrics=["reach"])
group = result["metrics"][0]["groups"][0]
for judgment in group["judgments"]:
    print(judgment["title"], "—", judgment["state_label"])
    for part in judgment["detail_parts"]:
        if "calc" in part:
            calc = next(c for c in result["calcs"] if c["id"] == part["calc"])
            print("   ", calc["text"], "=", calc["formula"])
        else:
            print("   ", part["text"], end="")
```

With three records this prints a `measured` level and `impossible` for the trend, the
newest-record comparison, the limit and the forecast, each with the arithmetic that says
why it is impossible at that count.

## 10. Versioning

`engine_version` is the version of the rules. The state names, the metric keys and the
field names above are stable; new metrics and new rates are additive. If a rule changes,
the version changes, and Rook can show which version produced a judgment it stored.
