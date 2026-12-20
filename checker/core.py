"""Split policy answers and retrieve candidate evidence using lexical overlap."""

import re
from decimal import Decimal


STOP = set("a an the of to for is are was were be can may must will in on at by "
           "as and or if only within up it its their your our you we they do does".split())
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
SENTENCE = re.compile(r"(?<=[.!?;])\s+")
# Split coordinated clauses when the second has an explicit subject.
CLAUSE = re.compile(r",?\s+(?:and|but)\s+(?=(?:we|you|they|it|customers)\b)", re.I)


def split_claims(text):
    claims = []
    for line in text.splitlines():
        for sentence in SENTENCE.split(BULLET.sub("", line).strip()):
            claims.extend(part.strip() for part in CLAUSE.split(sentence) if part.strip())
    return claims


def _terms(text):
    words = re.findall(r"[a-z]+|\d+(?:\.\d+)?", _normalize(text))
    return [word for word in words if word not in STOP]


NUMBERS = dict(zip("zero one two three four five six seven eight nine ten".split(), map(str, range(11))))
NEGATION = re.compile(r"\b(?:not|never|no)\b")
QUANTITY = re.compile(
    r"\b(?:(within|up to|at most|at least|exactly) )?(\d+(?:\.\d+)?) "
    r"(business days?|days?|weeks?|hours?|months?|dollars?|percent)\b"
)


def _normalize(text):
    text = text.lower().replace("’", "'").replace("cannot", "can not").replace("n't", " not")
    return re.sub(r"\b[a-z]+\b", lambda m: NUMBERS.get(m[0], m[0]), text)


def _quantity(match):
    bound, value, unit = match.groups()
    value = Decimal(value)
    unit = unit.rstrip("s")
    if unit in {"week", "day", "hour"}:
        value *= {"week": 168, "day": 24, "hour": 1}[unit]
        unit = "hour"
    low = 0 if bound in {"within", "up to", "at most"} else value
    high = Decimal("Infinity") if bound == "at least" else value
    return unit, low, high


EXCEPTION = re.compile(r"(?:this (?:excludes|does not apply to)|except for) (.+?)[.!?]?$", re.I)


def _excerpts(reference):
    excerpts = []
    for sentence in split_claims(reference):
        if excerpts and EXCEPTION.fullmatch(sentence):
            excerpts[-1] += "\n" + sentence
        else:
            excerpts.append(sentence)
    return excerpts


def rank_excerpts(claim, reference):
    """Return excerpts with shared terms, strongest first, in source order on ties."""
    terms = _terms(claim)
    vocabulary = set(terms)
    pairs = set(zip(terms, terms[1:]))
    matches = []
    for excerpt in _excerpts(reference):
        words = _terms(excerpt)
        shared = vocabulary.intersection(words)
        if shared:
            overlap = len(shared) / len(vocabulary.union(words))
            adjacent = len(pairs.intersection(zip(words, words[1:])))
            matches.append(((overlap, adjacent), excerpt))
    matches.sort(key=lambda match: match[0], reverse=True)
    return [excerpt for _, excerpt in matches]


def _classify(claim, excerpt):
    answer, source = map(_normalize, (claim, excerpt))
    # Compare topic words independently of polarity and quantities.
    def topic(text):
        return set(_terms(NEGATION.sub("", QUANTITY.sub("", text))))

    stated, policy = topic(answer), topic(source)
    common = stated & policy
    if not common or len(common) / len(stated) < 0.5:
        return "unsupported", "No excerpt closely matches the subject and action."
    if stated - policy:
        extra = ", ".join(sorted(stated - policy))
        return "partial", f"The excerpt matches part of the claim but does not establish: {extra}."
    missing = policy - stated
    if missing:
        return "partial", "The claim omits policy wording: " + ", ".join(sorted(missing)) + "."
    if re.search(r"\b(?:if|only)\b", source) and not re.search(r"\b(?:if|only)\b", answer):
        return "partial", "The claim drops the policy's restriction."
    if bool(NEGATION.search(answer)) != bool(NEGATION.search(source)):
        return "contradicted", "The excerpt states the opposite polarity."
    amounts, limits = ([m for m in QUANTITY.finditer(text)] for text in (answer, source))
    if len(amounts) != len(limits):
        return "partial", "The claim and excerpt specify different numbers of quantities."
    for amount, limit in zip(amounts, limits):
        unit, low, high = _quantity(amount)
        ref_unit, ref_low, ref_high = _quantity(limit)
        if unit != ref_unit:
            return "partial", f"The units differ: {amount[3]} versus {limit[3]}."
        if high < ref_low or low > ref_high:
            return "contradicted", f"Conflicting quantities: {amount[0]} versus {limit[0]}."
        if re.search(r"\b(?:may|can|eligible|accepted)\b", source) and high > ref_high:
            return "contradicted", f"The claimed eligibility window exceeds {limit[0]}."
        if low > ref_low or high < ref_high:
            return "partial", f"The excerpt does not guarantee {amount[0]}."
    return "supported", "The topic, qualifiers, and polarity match the excerpt."


def _with_context(claim, excerpt):
    parts = split_claims(excerpt)
    if len(parts) < 2:
        return _classify(claim, excerpt)
    rule = parts[0]
    verdict, reason = _classify(claim, rule)
    for exception in parts[1:]:
        group = EXCEPTION.fullmatch(exception)[1]
        # "Refurbished models" can qualify "speakers" in the preceding rule.
        qualifiers = set(_terms(group)) - set(_terms(rule)) - {"items", "models", "products"}
        if qualifiers and qualifiers <= set(_terms(claim)):
            scoped = re.sub(r"^all\s+", "", rule, flags=re.I)
            # Compare with the rule as it would apply to this excluded group.
            scoped = " ".join(sorted(qualifiers)) + " " + scoped
            scoped_verdict, _ = _classify(claim, scoped)
            if scoped_verdict == "supported":
                return "contradicted", f"The policy explicitly excludes {group}."
            if NEGATION.search(_normalize(claim)) and _classify(
                NEGATION.sub("", _normalize(claim)), scoped
            )[0] == "supported":
                return "supported", f"The policy explicitly excludes {group}."
    if verdict == "supported":
        if re.search(r"\b(all|every)\b", claim, re.I):
            return "contradicted", "The universal claim includes the explicitly excluded group."
        return "partial", "The claim omits the adjacent policy exception."
    return verdict, reason


def check(reference, answer):
    results = []
    for claim in split_claims(answer):
        candidates = rank_excerpts(claim, reference)
        excerpt = candidates[0] if candidates else ""
        verdict, reason = _with_context(claim, excerpt)
        results.append(dict(claim=claim, verdict=verdict, reason=reason,
                            matched_excerpt=excerpt if verdict != "unsupported" else ""))
    return results
