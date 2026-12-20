# Grounded or not

Check each claim in a support answer against a supplied policy. The checker runs offline with Python 3 and the standard library. The tests require pytest.

## Run

From the repository root, run:

```sh
python -m checker --reference "Opened speakers cannot be returned." --answer "Opened speakers can be returned. Members receive complimentary headphones."
```

```text
[contradicted] Opened speakers can be returned.
  The excerpt states the opposite polarity.
  Evidence: Opened speakers cannot be returned.
[unsupported] Members receive complimentary headphones.
  No excerpt closely matches the subject and action.
```

Each argument accepts literal text or an existing UTF-8 file path. Add `--json` for an array with `claim`, `verdict`, `matched_excerpt`, and `reason`. Python callers can use `checker.core.check(reference, answer)`.

## Test

```sh
pytest
```

[The tests](tests/test_checker.py) contain the speaker support policy and four worked examples. They also exercise a mixed answer, numeric bounds, unit conversions, and the CLI.

## How verdicts work

[The checker](checker/core.py) splits sentences, bullets, and simple coordinated clauses. It ranks excerpts by the fraction of distinct content words shared across both texts, breaking ties with adjacent word pairs and then source order. It checks the highest-ranked excerpt.

| Verdict | Decision |
| --- | --- |
| Supported | Topic words and qualifiers match, polarity agrees, and the policy supports the claimed range. |
| Partial | The topic overlaps, but a detail changes, a condition disappears, or the claim makes a stronger promise. |
| Unsupported | Fewer than half of the claim's topic words match or there are no shared topic words. |
| Contradicted | On a matching topic, polarity reverses, numeric ranges are disjoint, or the claim extends a recognized eligibility cutoff. |

For example, a promise of delivery within five days is **partial** against a ten-day maximum. A promise that delivery takes at least fifteen days is **contradicted**. Business days are a separate unit because conversion to calendar days requires a calendar and start date.

## Limits and one change for v2

“Free shipping” and “waived postage” share no words, so a valid paraphrase can score as unsupported. Conversely, exchanging the buyer and seller in a sentence can preserve every word while reversing who owes a refund. The checker also compares quantities in mention order and handles only simple negation.

The checker groups an explicit follow-up such as “This excludes refurbished models” with the immediately preceding rule. It quotes both sentences when checking replacement eligibility. This heuristic handles phrases starting with “This excludes”, “This does not apply to”, or “Except for”. More distant exceptions and indirect wording can still be missed.

With more time I would track who performs each action, starting with paired tests for “the buyer pays the seller” and “the seller pays the buyer.”
