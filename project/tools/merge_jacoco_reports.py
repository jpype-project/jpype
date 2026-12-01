#!/usr/bin/env python3
"""Merge two JaCoCo XML reports covering the *same* Java source tree but
collected from two different test suites compiled by two different build
systems (ant vs Maven).  The two suites' raw .exec files can't just be
`jacoco:merge`'d: ant and Maven produce non-CRC-identical classfiles for
the same source, so JaCoCo can't correlate one suite's exec data against
the other's classes.

Instead this merges at the *method* level using (class, method name+desc)
as the join key, which is stable across the two compilations even though
raw bytecode isn't: a method counts as covered if EITHER suite covered it.
This is a semantic OR, not a byte-exact instruction-hit merge -- it answers
"did any test exercise this method", which is what coverage-gap analysis
actually needs, at the cost of exact partial-coverage precision within a
method (a method covered 10% by suite A and 90% by suite B is reported as
just "covered", not "100% covered").

Usage:
    python3 project/tools/merge_jacoco_reports.py report_a.xml report_b.xml \
        --out merged_summary.tsv
"""
import argparse
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict


def load_report(path):
    """Returns {class_name: {(method_name, desc): (missed_instr, covered_instr)}}"""
    tree = ET.parse(path)
    root = tree.getroot()
    classes = {}
    for pkg in root.findall("package"):
        for cls in pkg.findall("class"):
            cls_name = cls.get("name")
            methods = {}
            for m in cls.findall("method"):
                key = (m.get("name"), m.get("desc"))
                missed = covered = 0
                for c in m.findall("counter"):
                    if c.get("type") == "INSTRUCTION":
                        missed = int(c.get("missed"))
                        covered = int(c.get("covered"))
                methods[key] = (missed, covered)
            classes[cls_name] = methods
    return classes


def merge(classes_a, classes_b):
    """Returns {class_name: (missed_instr, total_instr, [uncovered_method_names])}"""
    all_classes = set(classes_a) | set(classes_b)
    result = {}
    for cls_name in all_classes:
        methods_a = classes_a.get(cls_name, {})
        methods_b = classes_b.get(cls_name, {})
        all_methods = set(methods_a) | set(methods_b)
        total = 0
        missed = 0
        uncovered = []
        for key in all_methods:
            ma = methods_a.get(key)
            mb = methods_b.get(key)
            total_a = sum(ma) if ma else 0
            total_b = sum(mb) if mb else 0
            method_total = max(total_a, total_b)
            covered_anywhere = (ma is not None and ma[1] > 0) or (mb is not None and mb[1] > 0)
            total += method_total
            if not covered_anywhere:
                missed += method_total
                if method_total > 0:
                    uncovered.append(key[0])
        result[cls_name] = (missed, total, sorted(set(uncovered)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report_a")
    parser.add_argument("report_b")
    parser.add_argument("--out", default=None, help="TSV output path (default: stdout)")
    args = parser.parse_args()

    classes_a = load_report(args.report_a)
    classes_b = load_report(args.report_b)
    merged = merge(classes_a, classes_b)

    rows = []
    total_missed = total_instr = 0
    for cls_name, (missed, total, uncovered_methods) in merged.items():
        if total == 0:
            continue
        pct = 100.0 * (total - missed) / total
        rows.append((pct, missed, total, cls_name, uncovered_methods))
        total_missed += missed
        total_instr += total
    rows.sort(key=lambda r: r[0])

    out = open(args.out, "w") if args.out else sys.stdout
    try:
        overall_pct = 100.0 * (total_instr - total_missed) / total_instr if total_instr else 0.0
        print(f"# Overall: {overall_pct:.1f}% instruction coverage "
              f"({total_instr - total_missed}/{total_instr})", file=out)
        print("pct\tmissed\ttotal\tclass\tuncovered_methods", file=out)
        for pct, missed, total, cls_name, uncovered_methods in rows:
            print(f"{pct:.0f}%\t{missed}\t{total}\t{cls_name}\t{','.join(uncovered_methods[:8])}",
                  file=out)
    finally:
        if args.out:
            out.close()


if __name__ == "__main__":
    main()
