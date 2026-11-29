"""Candidate links induced by grounded identifiers, projects and corroborating metadata."""

from collections import defaultdict
import re
import unicodedata


def normalized(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[^\W_]+", value))


def link_keys(profile, publisher):
    scoped = normalized(publisher)
    for item in profile.get("identifiers", ()):
        value = normalized(item["value"])
        if len(value) >= 6 and any(c.isdigit() for c in value) and any(c.isalpha() for c in value):
            yield ("identifier", scoped, value), item["value"]
    topics = {normalized(x) for x in profile.get("topics", ())}
    for item in profile.get("entities", ()):
        value = normalized(item["value"])
        if len(value) < 10 or len(value.split()) < 2:
            continue
        if item["kind"] == "project":
            yield ("project", scoped, value), item["value"]
        for topic in sorted(topics):
            if len(topic) >= 6 and topic != value:
                yield ("entity_and_topic", scoped, value, topic), f"{item['value']} / {topic}"


def related_files(assets, labels):
    buckets = defaultdict(list)
    for digest, row in labels.items():
        for key, value in dict(link_keys(row.get("profile", {}), assets[digest]["publisher"])).items():
            buckets[key].append((digest, value))
    related = defaultdict(dict)
    strengths = {"identifier": 3, "project": 2, "entity_and_topic": 1}
    for key, matches in buckets.items():
        if len(matches) < 2 or len(matches) > 32:
            continue
        strength = strengths[key[0]]
        for digest, value in matches:
            for other, _ in matches:
                if digest == other:
                    continue
                old = related[digest].get(other)
                if old is None or strength > old["strength"]:
                    related[digest][other] = {"kind": key[0], "value": value, "strength": strength}
    return related


VARIANTS = {
    "a1": ["Audit a defined population in one file when its IDs and inputs support the selected rule.",
           "Add a companion only when an external value, coding rule, or lookup is needed."],
    "b1": ["Compute a trend or comparison directly from a time-series or cross-sectional workbook.",
           "Use a separate report when its explanations or assumptions are necessary to interpret a computed result.",
           "A prestructured output workbook is optional unless explicitly choosing the fill-in variant."],
    "c5": ["Revise a supplied form as the single baseline. Designer can specify the change while required fields stay fixed.",
           "Use separate field specifications, compliance language or branding assets only when the chosen brief needs them."],
}


def variant_options(template):
    return VARIANTS.get(template.rsplit("/", 1)[-1].split("_", 1)[0], ())
