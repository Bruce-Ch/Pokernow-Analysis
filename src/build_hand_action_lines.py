#!/usr/bin/env python3
import argparse
import json
from collections import Counter
from pathlib import Path

import sys

sys.path.append(str(Path(__file__).resolve().parent))
from process_pokernow_csv import parse_hands  # noqa: E402


def normalize_player_name(name):
    if not name:
        return name
    return name.split("@", 1)[0].strip()


def action_to_code(action, street):
    # Note: include C for calls so preflop RC/RRC patterns are expressible.
    mapping = {
        "checks": "X",
        "bets": "B",
        "raise_to": "R",
        "calls": "C",
        "folds": "F",
    }
    return mapping.get(action, "")


def calc_hand_profit(hand):
    players = [hand["sb_player"], hand["bb_player"]]
    contributed = Counter()
    returned = Counter()
    collected = Counter()
    committed_round = Counter()

    for event in hand["events"]:
        kind = event["kind"]
        if kind == "street_start":
            committed_round = Counter()
            continue

        if kind == "post_blind":
            p = event["player"]
            amt = int(event["amount"])
            committed_round[p] += amt
            contributed[p] += amt
            continue

        if kind == "action":
            p = event["player"]
            act = event["action"]
            amt = int(event["amount"]) if event["amount"] is not None else 0
            if act in ("calls", "raise_to", "bets"):
                delta = max(0, amt - committed_round[p])
                committed_round[p] += delta
                contributed[p] += delta
            continue

        if kind == "uncalled_return":
            returned[event["player"]] += int(event["amount"])
            continue

        if kind == "collected":
            collected[event["player"]] += int(event["amount"])

    out = {}
    for p in players:
        if not p:
            continue
        out[p] = -contributed[p] + returned[p] + collected[p]
    return out


def build_street_lines(hand):
    streets = ["preflop", "flop", "turn", "river"]
    line_by_street = {s: "" for s in streets}
    by_player_street = {
        normalize_player_name(hand["sb_player"]): {s: "" for s in streets},
        normalize_player_name(hand["bb_player"]): {s: "" for s in streets},
    }

    current_street = "preflop"
    for e in hand["events"]:
        if e["kind"] == "street_start":
            current_street = e["street"]
            continue
        if e["kind"] != "action":
            continue
        street = current_street
        if street not in line_by_street:
            continue
        code = action_to_code(e["action"], street)
        if not code:
            continue
        line_by_street[street] += code
        pname = normalize_player_name(e["player"])
        if pname in by_player_street:
            by_player_street[pname][street] += code

    return line_by_street, by_player_street


def classify_pot_type_from_preflop_line(preflop_line):
    if preflop_line == "RC":
        return "SRP"
    if preflop_line == "RRC":
        return "3BP"
    if preflop_line == "RRRC":
        return "4BP"
    if preflop_line == "RRRRC":
        return "5BP"
    return "other"


def build_total_action_line(line_by_street):
    pre = line_by_street["preflop"]
    flop = line_by_street["flop"]
    turn = line_by_street["turn"]
    river = line_by_street["river"]

    if not flop:
        return f"pre:{pre}"

    pot_type = classify_pot_type_from_preflop_line(pre)
    parts = [flop]
    if turn:
        parts.append(turn)
    if river:
        parts.append(river)
    return f"{pot_type}:{'|'.join(parts)}"


def summarize_hands(csv_path: Path):
    raw_hands = parse_hands(csv_path)
    summaries = []

    for hand in raw_hands:
        sb = normalize_player_name(hand["sb_player"])
        bb = normalize_player_name(hand["bb_player"])

        # Normalize player names inside events for downstream processing.
        normalized_events = []
        for e in hand["events"]:
            e2 = dict(e)
            if e2.get("player"):
                e2["player"] = normalize_player_name(e2["player"])
            normalized_events.append(e2)
        hand2 = dict(hand)
        hand2["sb_player"] = sb
        hand2["bb_player"] = bb
        hand2["events"] = normalized_events

        line_by_street, by_player_street = build_street_lines(hand2)
        total_line = build_total_action_line(line_by_street)
        profit = calc_hand_profit(hand2)

        summaries.append(
            {
                "hand_no": hand["hand_no"],
                "hand_id": hand["hand_id"],
                "players": {"sb": sb, "bb": bb},
                "profit": {normalize_player_name(k): v for k, v in profit.items()},
                "street_lines": line_by_street,
                "street_lines_by_player": by_player_street,
                "total_action_line": total_line,
            }
        )

    return summaries


def main():
    parser = argparse.ArgumentParser(
        description="Build per-hand action lines and total line from PokerNow CSV."
    )
    parser.add_argument("input_csv", help="Path to PokerNow log CSV")
    parser.add_argument(
        "-o",
        "--output",
        default=str(Path("intermediate") / "poker_now_hand_action_lines.jsonl"),
        help="Output JSONL path",
    )
    args = parser.parse_args()

    summaries = summarize_hands(Path(args.input_csv))
    output_path = Path(args.output)
    with output_path.open("w", encoding="utf-8") as f:
        for s in summaries:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    print(f"hands={len(summaries)}")
    print(f"output={output_path}")


if __name__ == "__main__":
    main()
