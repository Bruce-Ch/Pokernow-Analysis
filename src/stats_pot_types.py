#!/usr/bin/env python3
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def normalize_player_name(name):
    if not name:
        return name
    return name.split("@", 1)[0].strip()


def load_hand_events(structured_jsonl: Path):
    by_hand = defaultdict(list)
    with structured_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            event = json.loads(line)
            by_hand[event["hand_no"]].append(event)

    hands = []
    for hand_no in sorted(by_hand.keys()):
        raw_events = sorted(by_hand[hand_no], key=lambda e: e["seq_in_hand"])
        events = []
        for e in raw_events:
            e2 = dict(e)
            if e2.get("player"):
                e2["player"] = normalize_player_name(e2["player"])
            if e2.get("start_stacks"):
                e2["start_stacks"] = {
                    normalize_player_name(p): v for p, v in e2["start_stacks"].items()
                }
            events.append(e2)
        first = events[0]
        hands.append(
            {
                "hand_no": hand_no,
                "hand_id": first["hand_id"],
                "sb_player": normalize_player_name(first["sb_player"]),
                "bb_player": normalize_player_name(first["bb_player"]),
                "events": events,
            }
        )
    return hands


def extract_preflop_actions(hand):
    return [
        e
        for e in hand["events"]
        if e["kind"] == "action" and e["street"] == "preflop"
    ]


def get_preflop_folder(hand):
    preflop = extract_preflop_actions(hand)
    for e in reversed(preflop):
        if e["action"] == "folds":
            return e["player"]
    return None


def get_preflop_fold_context(hand):
    """
    Return fold context for the final preflop folder:
    - direct_fold: folder folded before making any preflop raise
    - open_fold: folder had raised preflop before folding
    """
    preflop = extract_preflop_actions(hand)
    folder = None
    fold_idx = None
    for i in range(len(preflop) - 1, -1, -1):
        if preflop[i]["action"] == "folds":
            folder = preflop[i]["player"]
            fold_idx = i
            break
    if folder is None:
        return None

    raised_before_fold = any(
        e["player"] == folder and e["action"] == "raise_to" for e in preflop[:fold_idx]
    )
    return "open_fold" if raised_before_fold else "direct_fold"


def get_preflop_last_raiser(hand):
    preflop = extract_preflop_actions(hand)
    for e in reversed(preflop):
        if e["action"] == "raise_to":
            return e["player"]
    return None


def reached_flop(hand):
    return any(
        e["kind"] == "street_start" and e["street"] == "flop" for e in hand["events"]
    )


def classify_postflop_pot_type(hand):
    """
    Classify hands that reached flop by preflop action pattern:
    - SRP: SB raise, BB call, and only one raise total.
    - 3BP: raises are [SB, BB], then SB calls BB's raise.
    - 4BP: raises are [SB, BB, SB], then BB calls SB's raise.
    - 5BP: raises are [SB, BB, SB, BB], then SB calls BB's raise.
    - other: anything else.
    """
    sb = hand["sb_player"]
    bb = hand["bb_player"]
    preflop = extract_preflop_actions(hand)

    raises = [e for e in preflop if e["action"] == "raise_to"]
    calls = [e for e in preflop if e["action"] == "calls"]
    raisers = [e["player"] for e in raises]

    if len(raises) == 1 and raisers == [sb]:
        if calls and calls[-1]["player"] == bb:
            return "SRP"

    if len(raises) == 2 and raisers == [sb, bb]:
        if calls and calls[-1]["player"] == sb:
            return "3BP"

    if len(raises) == 3 and raisers == [sb, bb, sb]:
        if calls and calls[-1]["player"] == bb:
            return "4BP"

    if len(raises) == 4 and raisers == [sb, bb, sb, bb]:
        if calls and calls[-1]["player"] == sb:
            return "5BP"

    return "other"


def calc_pot_type_counts(hands):
    counts = Counter()
    for hand in hands:
        if not reached_flop(hand):
            counts["preflop_pot"] += 1
            continue
        counts[classify_postflop_pot_type(hand)] += 1
    return counts


def calc_preflop_pot_breakdown(hands):
    """
    For hands ending preflop, split by:
    - who is SB
    - who folded preflop
    """
    breakdown = Counter()
    for hand in hands:
        if reached_flop(hand):
            continue
        sb = hand["sb_player"]
        folder = get_preflop_folder(hand)
        key = f"SB={sb} | folder={folder or 'unknown'}"
        breakdown[key] += 1
    return breakdown


def calc_hand_profits_from_events(hands):
    """
    Compute exact per-hand profit using action/settlement events:
    profit = -contribution + uncalled_return + collected
    """
    profits_by_hand = {}

    for hand in hands:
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
                    # PokerNow logs calls/raises as "to X" on that street.
                    delta = max(0, amt - committed_round[p])
                    committed_round[p] += delta
                    contributed[p] += delta
                continue

            if kind == "uncalled_return":
                returned[event["player"]] += int(event["amount"])
                continue

            if kind == "collected":
                collected[event["player"]] += int(event["amount"])

        hand_profit = {}
        for p in players:
            if not p:
                continue
            hand_profit[p] = -contributed[p] + returned[p] + collected[p]
        profits_by_hand[hand["hand_no"]] = hand_profit

    return profits_by_hand


def calc_postflop_joint_type_aggressor_profit(hands):
    """
    For postflop pots, classify by:
    - pot type (SRP/3BP/4BP/5BP/other)
    - preflop last raiser (aggressor)
    Also aggregate each player's profit within each joint class.
    """
    profits_by_hand = calc_hand_profits_from_events(hands)
    out = {}

    for hand in hands:
        if not reached_flop(hand):
            continue
        pot_type = classify_postflop_pot_type(hand)
        aggressor = get_preflop_last_raiser(hand) or "unknown"
        key = f"{pot_type} | aggressor={aggressor}"
        if key not in out:
            out[key] = {"count": 0, "profit_by_player": Counter()}
        out[key]["count"] += 1

        hand_profit = profits_by_hand.get(hand["hand_no"], {})
        for p, v in hand_profit.items():
            out[key]["profit_by_player"][p] += v

    return out


def calc_preflop_sb_folder_with_profit(hands):
    out = {}
    total_profit = Counter()
    profits_by_hand = calc_hand_profits_from_events(hands)
    for hand in hands:
        if reached_flop(hand):
            continue
        sb = hand["sb_player"]
        folder = get_preflop_folder(hand) or "unknown"
        fold_context = get_preflop_fold_context(hand)
        if sb == folder and fold_context:
            key = f"SB={sb} | folder={folder} | {fold_context}"
        else:
            key = f"SB={sb} | folder={folder}"
        if key not in out:
            out[key] = {"count": 0}
        out[key]["count"] += 1

        hand_profit = profits_by_hand.get(hand["hand_no"], {})
        for p, v in hand_profit.items():
            total_profit[p] += v
    return out, total_profit


def calc_postflop_type_aggressor_with_profit(hands, target_type):
    out = {}
    profits_by_hand = calc_hand_profits_from_events(hands)
    for hand in hands:
        if not reached_flop(hand):
            continue
        pot_type = classify_postflop_pot_type(hand)
        if pot_type != target_type:
            continue
        aggressor = get_preflop_last_raiser(hand) or "unknown"
        key = f"aggressor={aggressor}"
        if key not in out:
            out[key] = {"count": 0, "profit_by_player": Counter()}
        out[key]["count"] += 1

        hand_profit = profits_by_hand.get(hand["hand_no"], {})
        for p, v in hand_profit.items():
            out[key]["profit_by_player"][p] += v
    return out


def main():
    parser = argparse.ArgumentParser(description="Count total hands and pot types.")
    parser.add_argument(
        "structured_jsonl",
        nargs="?",
        default=str(Path("intermediate") / "poker_now_structured_actions.jsonl"),
        help="Path to structured actions JSONL",
    )
    args = parser.parse_args()

    hands = load_hand_events(Path(args.structured_jsonl))
    counts = calc_pot_type_counts(hands)
    preflop_breakdown, preflop_total_profit = calc_preflop_sb_folder_with_profit(hands)
    srp_with_profit = calc_postflop_type_aggressor_with_profit(hands, "SRP")
    bp3_with_profit = calc_postflop_type_aggressor_with_profit(hands, "3BP")
    other_with_profit = calc_postflop_type_aggressor_with_profit(hands, "other")

    print(f"total_hands={len(hands)}")

    print(f"\npreflop_pot_count={counts.get('preflop_pot', 0)}")
    for key in sorted(preflop_breakdown.keys()):
        item = preflop_breakdown[key]
        print(f"{key} => count={item['count']}")
    print("preflop_total_profit:")
    for player in sorted(preflop_total_profit.keys()):
        print(f"  {player}: profit={preflop_total_profit[player]}")

    print(f"\nSRP_count={counts.get('SRP', 0)}")
    for key in sorted(srp_with_profit.keys()):
        item = srp_with_profit[key]
        print(f"{key} => count={item['count']}")
        for player in sorted(item["profit_by_player"].keys()):
            print(f"  {player}: profit={item['profit_by_player'][player]}")

    print(f"\n3BP_count={counts.get('3BP', 0)}")
    for key in sorted(bp3_with_profit.keys()):
        item = bp3_with_profit[key]
        print(f"{key} => count={item['count']}")
        for player in sorted(item["profit_by_player"].keys()):
            print(f"  {player}: profit={item['profit_by_player'][player]}")

    print(f"\nother_count={counts.get('other', 0)}")
    for key in sorted(other_with_profit.keys()):
        item = other_with_profit[key]
        print(f"{key} => count={item['count']}")
        for player in sorted(item["profit_by_player"].keys()):
            print(f"  {player}: profit={item['profit_by_player'][player]}")


if __name__ == "__main__":
    main()
