"""Render publication figures and statistics for an audited screening run."""

import argparse
from collections import Counter, defaultdict
import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/office-seed-screen-mpl")

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

from agents import citations
from evidence import atomic_json
from screen import EXPECTED, read_json, read_rows


COLORS = {"primary": "#198871", "auxiliary": "#507bb9", "review": "#d39d38", "exclude": "#a35566"}
STATUSES = tuple(COLORS)
FIGURE_DPI = 220


def save(fig, out, name):
    for suffix in ("pdf", "png"):
        fig.savefig(out / (name + "." + suffix), dpi=FIGURE_DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_ring(by_domain, nested, subtitle, filename, out, sector_label="domain"):
    fig, ax = plt.subplots(figsize=(10, 6.1))
    fig.subplots_adjust(right=.68)
    palette = plt.get_cmap("tab20").colors
    ranked = sorted(by_domain, key=lambda domain: (-by_domain[domain], domain))
    if not ranked:
        ax.text(.5, .5, "0", ha="center", va="center", fontsize=38, color="#25354a", transform=ax.transAxes)
        ax.axis("off")
        ax.set_title(subtitle)
        save(fig, out, filename)
        return
    others = f"Other {sector_label}s"
    grouped = ranked[:13] + ([others] if len(ranked) > 13 else [])
    counts = {domain: by_domain[domain] for domain in grouped if domain != others}
    if len(ranked) > 13:
        counts[others] = sum(by_domain[d] for d in ranked[13:])
    palette_by_domain = {d: palette[i % len(palette)] for i, d in enumerate(grouped)}
    wedges = [palette_by_domain[d] for d in grouped]
    ax.pie(list(counts.values()), colors=wedges, startangle=90, counterclock=False, radius=.83 if nested else 1,
           wedgeprops={"width": .27 if nested else .34, "edgecolor": "white", "linewidth": .75})
    if nested:
        sizes, outer_colors = [], []
        reasons = sorted({reason for values in nested.values() for reason in values})
        reason_colors = {reason: palette[(2*i+1)%20] for i, reason in enumerate(reasons)}
        for domain in grouped:
            counter = nested.get(domain, Counter())
            if domain == others:
                counter = sum((nested[d] for d in ranked[13:]), Counter())
            for reason in reasons:
                if counter[reason]:
                    sizes.append(counter[reason])
                    outer_colors.append(reason_colors[reason])
        ax.pie(sizes, colors=outer_colors, startangle=90, counterclock=False, radius=1,
               wedgeprops={"width": .15, "edgecolor": "white", "linewidth": .6})
        handles = [Patch(facecolor=c, label=r.replace("_", " ")) for r,c in reason_colors.items()]
        ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -.03), ncol=min(3, len(handles)),
                  frameon=False, title="Outer ring · exclusion reason", fontsize=8)
    ax.text(0, .045, f"{sum(by_domain.values()):,}", ha="center", va="center", fontsize=29, weight="bold", color="#213750")
    known_domains = len(set(by_domain) - {"Undetermined"})
    ax.text(0, -.115, f"{known_domains} {sector_label}s", ha="center", va="center", fontsize=10, color="#435369")
    ax.set_title(subtitle, loc="left", fontsize=15, weight="bold", pad=15)
    fig.legend(handles=[Patch(facecolor=palette_by_domain[d], label=f"{d}  ({counts[d]:,})") for d in grouped],
               loc="center left", bbox_to_anchor=(.69, .53), frameon=False, title=sector_label.capitalize(), fontsize=9)
    save(fig, out, filename)


def status_plot(by_domain, out):
    domains = sorted(by_domain, key=lambda d: (-sum(by_domain[d].values()), d))
    fig, ax = plt.subplots(figsize=(10.1, 8.0))
    y = np.arange(len(domains))
    offset = np.zeros(len(domains))
    for outcome in STATUSES:
        bars = np.array([by_domain[d][outcome] for d in domains])
        ax.barh(y, bars, left=offset, label=outcome.title(), color=COLORS[outcome], height=.68)
        offset += bars
    ax.set_yticks(y, labels=domains)
    ax.invert_yaxis()
    ax.set_xlabel("Unique source files")
    ax.set_title("File-screening decisions by domain", loc="left", weight="bold")
    ax.grid(axis="x", color="#e8ecf1", zorder=0)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False, ncol=2)
    save(fig, out, "screening_by_domain")


def package_plot(packages, out):
    categories = sorted({p["macro"] for p in packages})
    single = Counter(p["macro"] for p in packages if len(p["files"]) == 1)
    multi = Counter(p["macro"] for p in packages if len(p["files"]) > 1)
    fig, ax = plt.subplots(figsize=(8.0, 3.5))
    index = np.arange(len(categories))
    ax.bar(index, [single[c] for c in categories], color="#507bb9", label="Single attachment", width=.64)
    ax.bar(index, [multi[c] for c in categories], bottom=[single[c] for c in categories], color="#198871",
           label="Multiple attachments", width=.64)
    ax.set_xticks(index, labels=categories)
    ax.set_xlabel("Template macro category")
    ax.set_ylabel("Selected seed packages")
    ax.set_title("Seed-package diversity and attachment counts", loc="left", weight="bold")
    ax.grid(axis="y", color="#e8ecf1")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    save(fig, out, "package_coverage")


def coverage(rows, field):
    return dict(Counter(row[field] for row in rows).most_common())


def summarize(out):
    labels = read_rows(out / "classification.jsonl")
    contents = read_rows(out / "inventory.jsonl")
    package_reviews = read_rows(out / "package_reviews.jsonl")
    packages = read_rows(out / "seed_packages.jsonl")
    timing = read_json(out / "screen_timing.json")
    inventory_ids = {r["id"] for r in contents}
    if len(labels) != EXPECTED or len(inventory_ids) != EXPECTED or {r["id"] for r in labels} != inventory_ids:
        raise ValueError("final figures require 5,500 distinct classification rows")
    labelled = {record["id"]: record for record in labels}
    proposals = {p["id"]: p for p in package_reviews}
    used = set()
    for packet in packages:
        audit = proposals[packet["id"]]
        if audit["status"] != "approved" or audit["check_status"] != "passed" or packet["files"] != audit["files"]:
            raise ValueError(f"unchecked seed package {packet['id']}")
        for member in packet["files"]:
            digest = member["id"]
            label = labelled[digest]
            if digest in used or label["status"] not in {"primary", "auxiliary"} or label["check_status"] != "passed":
                raise ValueError(f"duplicated or unchecked package member {digest}")
            card = read_json(out / "cards" / f"{digest}.json")
            citations(card, member["citations"])
            if card["integrity"] != "ok" or not Path(member["local_path"]).is_file():
                raise ValueError(f"missing or invalid package member {digest}")
            used.add(digest)
    classified = timing["classification"].get("accounted_for", timing["classification"]["completed"])
    if classified != len(labels) or timing["selected"] != len(packages):
        raise ValueError("timing ledger diverges from screened artifacts")
    by_domain = defaultdict(Counter)
    nested = defaultdict(Counter)
    for row in labels:
        by_domain[row["work_domain"]][row["status"]] += 1
        if row["status"] == "exclude":
            nested[row["work_domain"]][row["reason"]] += 1
    excluded = [r for r in labels if r["status"] == "exclude"]
    held = [r for r in labels if r["status"] == "review"]
    all_templates = Counter(a["template_id"] for r in labels for a in r["assignments"])
    return labels, packages, by_domain, nested, {
        "identity": timing["identity"], "unique_files": len(labels),
        "domains": len(set(by_domain) - {"Undetermined"}), "disposition": coverage(labels, "status"),
        "by_domain": {domain: {status: by_domain[domain][status] for status in STATUSES} for domain in sorted(by_domain)},
        "exclusions": {"files": len(excluded), "domains": len(set(nested) - {"Undetermined"}),
                       "undetermined": sum(nested["Undetermined"].values()) if "Undetermined" in nested else 0,
                       "by_domain": coverage(excluded, "work_domain"), "by_source_domain": coverage(excluded, "domain"),
                       "by_reason": coverage(excluded, "reason"), "by_format": coverage(excluded, "ext"),
                       "domain_by_reason": {k: dict(v) for k, v in nested.items()}},
        "holds": {"files": len(held), "source_domains": len({r["domain"] for r in held}), "by_reason": coverage(held, "reason")},
        "assignments": dict(all_templates.most_common()),
        "missing_explicit_license_reference": sum(not r["explicit_license_reference"] for r in contents),
        "packages": {"proposal_count": len(package_reviews), "proposal_disposition": coverage(package_reviews, "status"),
                     "selected": len(packages), "by_domain": coverage(packages, "domain"),
                     "by_format": coverage(packages, "format"), "by_macro": coverage(packages, "macro"),
                     "by_template": coverage(packages, "template_id"), "by_publisher": coverage(packages, "publisher"),
                     "by_file_count": dict(Counter(len(r["files"]) for r in packages))},
        "evidence_timing": read_json(out / "evidence_timing.json"), "screen_timing": timing,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--inventory-only", action="store_true", help="plot the source pool before screening")
    args = parser.parse_args()
    folder = args.out / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    if args.inventory_only:
        rows = read_rows(args.out / "inventory.jsonl")
        if len(rows) != EXPECTED or len({r["id"] for r in rows}) != EXPECTED:
            raise ValueError("inventory figure requires 5,500 distinct source files")
        domains = Counter(r["domain"].casefold() for r in rows)
        plot_ring(domains, None, "Source pool before screening", "source_pool_domains", folder, sector_label="source topic")
        atomic_json(args.out / "inventory_summary.json", {
            "unique_files": len(rows), "source_topic_labels": len(domains), "by_source_topic": dict(domains.most_common()),
            "by_format": coverage(rows, "ext"), "integrity": coverage(rows, "integrity"),
            "sufficient_extracted_evidence": sum(r["body_chars"] >= 20 and r["integrity"] == "ok" for r in rows),
            "parser_problem": sum(bool(r["extraction_problem"]) for r in rows),
            "missing_explicit_license_reference": sum(not r["explicit_license_reference"] for r in rows),
            "evidence_timing": read_json(args.out / "evidence_timing.json"),
        })
    else:
        _, packages, by_domain, nested, report = summarize(args.out)
        plot_ring(report["exclusions"]["by_domain"], nested, "Excluded source files by domain",
                  "excluded_domains", folder)
        status_plot(by_domain, folder)
        if packages:
            package_plot(packages, folder)
        atomic_json(args.out / "analysis_summary.json", report)


if __name__ == "__main__":
    main()
