import json
import subprocess
import sys

from checker.core import check, rank_excerpts, split_claims


POLICY = """Customers may return unopened speakers within 30 days of delivery.
To start a return, send the order number and a photo of the sealed box to the support team.
The team emails a return label after it approves the request.
Keep the carrier receipt until the warehouse confirms that the parcel has arrived.
Opened speakers cannot be returned.
Refunds usually appear on the original payment card within ten business days after inspection.
If a parcel arrives damaged, contact support before sending the parcel back.
Include a photo of the packaging so the team can record the damage.
Replacement cables can be ordered through the accessories page using the model number printed on the speaker.
Support replies to email on weekdays and processes requests in the order they arrive.
Customers who move before a replacement ships should email their new address and order number."""

RETURN_RULE = "Customers may return unopened speakers within 30 days of delivery."
OPENED_RULE = "Opened speakers cannot be returned."

# Claim, expected verdict, expected evidence, reason.
EXAMPLES = [
    ("Customers can return unopened speakers within 30 days of delivery.",
     "supported", RETURN_RULE, "Both the unopened condition and delivery window match."),
    ("Members receive complimentary headphones.", "unsupported", "",
     "The policy mentions no headphone perk."),
    ("Customers may return speakers within 30 days of delivery.", "partial",
     RETURN_RULE, "The claim omits the unopened condition."),
    ("Opened speakers can be returned.", "contradicted", OPENED_RULE,
     "The policy explicitly rules out returns for opened speakers."),
]


def test_split_claims():
    answer = "1. Keep the receipt. Email support.\n- We send a label and you pack the box."
    assert split_claims(answer) == [
        "Keep the receipt.", "Email support.", "We send a label", "you pack the box."
    ]


def test_retrieve_example_evidence():
    for claim, _, excerpt, _ in EXAMPLES:
        assert rank_excerpts(claim, POLICY)[:1] == ([excerpt] if excerpt else [])


def test_mixed_answer():
    results = check(POLICY, "\n".join("- " + row[0] for row in EXAMPLES))
    assert [(r["claim"], r["verdict"], r["matched_excerpt"]) for r in results] == [
        (claim, verdict, excerpt) for claim, verdict, excerpt, _ in EXAMPLES
    ]
    assert all(r["reason"] for r in results)


def test_time_ranges():
    reference = "Refunds arrive within ten days."
    for timeframe, expected in [
        ("within 240 hours", "supported"), ("within 5 days", "partial"),
        ("at least 15 days", "contradicted"), ("within 10 business days", "partial"),
    ]:
        assert check(reference, f"Refunds arrive {timeframe}.")[0]["verdict"] == expected
    assert check(reference, "Support replies within ten days.")[0]["verdict"] == "unsupported"


def test_adjacent_exception():
    rule = "All speakers qualify for replacement."
    exception = "This excludes refurbished models."
    reference = f"{rule} {exception} Delivery is free."
    for claim, verdict in [
        ("Refurbished speakers qualify for replacement.", "contradicted"),
        ("Refurbished speakers do not qualify for replacement.", "supported"),
        (rule, "contradicted"),
        ("Speakers qualify for replacement.", "partial"),
    ]:
        result = check(reference, claim)[0]
        assert result["verdict"] == verdict
        assert result["matched_excerpt"].splitlines() == [rule, exception]
    assert check(reference, "Delivery is free.")[0]["verdict"] == "supported"


def test_cli_file_and_raw_text(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text(POLICY, encoding="utf-8")
    claim = EXAMPLES[0][0]
    output = subprocess.check_output(
        [sys.executable, "-m", "checker", "--reference", str(path), "--answer", claim, "--json"],
        text=True,
    )
    assert json.loads(output) == check(POLICY, claim)
