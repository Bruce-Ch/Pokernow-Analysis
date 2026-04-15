#!/usr/bin/env python3
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def outcome_label(profit: int) -> str:
    if profit > 0:
        return "win"
    if profit < 0:
        return "loss"
    return "even"


def load_rows(path: Path):
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(
        description="Count total_action_line frequencies by BTN and BTN profit sign."
    )
    parser.add_argument(
        "hand_action_lines_jsonl",
        nargs="?",
        default=str(Path("intermediate") / "poker_now_hand_action_lines.jsonl"),
        help="Path to poker_now_hand_action_lines.jsonl",
    )
    args = parser.parse_args()

    counts = Counter()  # (btn, line) -> n
    showdown_outcome_counts = Counter()  # (btn, line, outcome) -> n (showdown only)
    showdown_counts = Counter()  # (btn, line) -> n (showdown only)
    btn_totals = Counter()  # (btn) -> hands

    for row in load_rows(Path(args.hand_action_lines_jsonl)):
        btn = row["players"]["sb"]
        total_line = row["total_action_line"]
        btn_profit = int(row["profit"].get(btn, 0))
        out = outcome_label(btn_profit)
        is_showdown = not str(total_line).endswith("F")
        counts[(btn, total_line)] += 1
        if is_showdown:
            showdown_counts[(btn, total_line)] += 1
            showdown_outcome_counts[(btn, total_line, out)] += 1
        btn_totals[btn] += 1

    # Output
    btns = sorted(btn_totals.keys())
    for btn in btns:
        total_hands = btn_totals[btn]
        print(f"BTN={btn} (hands={total_hands})")

        items = []
        for (b, line), c in counts.items():
            if b == btn:
                items.append((line, c))
        items.sort(key=lambda x: (-x[1], x[0]))

        for line, c in items:
            freq = c / total_hands if total_hands else 0.0
            sd = showdown_counts.get((btn, line), 0)
            if sd:
                w = showdown_outcome_counts.get((btn, line, "win"), 0)
                l = showdown_outcome_counts.get((btn, line, "loss"), 0)
                e = showdown_outcome_counts.get((btn, line, "even"), 0)
                extra = f" (W{w}/{sd} L{l}/{sd} E{e}/{sd})"
            else:
                extra = ""

            print(f"  {c}\t({freq:.2%})\t{line}{extra}")
        print()


if __name__ == "__main__":
    main()

