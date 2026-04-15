#!/usr/bin/env python3
import argparse
import json
from collections import defaultdict
from pathlib import Path


def normalize_player_name(name):
    if not name:
        return name
    return name.split("@", 1)[0].strip()


def load_hands(structured_jsonl: Path):
    by_hand = defaultdict(list)
    with structured_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            by_hand[e["hand_no"]].append(e)

    hands = []
    for hand_no in sorted(by_hand.keys()):
        events = sorted(by_hand[hand_no], key=lambda x: x["seq_in_hand"])
        first = events[0]
        hands.append(
            {
                "hand_no": hand_no,
                "hand_id": first["hand_id"],
                "sb_player": normalize_player_name(first["sb_player"]),
                "bb_player": normalize_player_name(first["bb_player"]),
                "events": [
                    {
                        **e,
                        "player": normalize_player_name(e["player"])
                        if e.get("player")
                        else None,
                    }
                    for e in events
                ],
            }
        )
    return hands


def get_street_actions(hand):
    by_street = {"preflop": [], "flop": [], "turn": [], "river": []}
    current_street = "preflop"
    for e in hand["events"]:
        if e["kind"] == "street_start":
            current_street = e["street"]
            continue
        if e["kind"] != "action":
            continue
        if current_street in by_street:
            by_street[current_street].append(e)
    return by_street


def is_srp(hand, by_street):
    """
    SRP definition used here:
    - preflop has exactly one raise_to by SB
    - BB calls
    - no further preflop raise_to
    - flop exists
    """
    pre = by_street["preflop"]
    if not any(e["kind"] == "street_start" and e["street"] == "flop" for e in hand["events"]):
        return False

    sb = hand["sb_player"]
    bb = hand["bb_player"]

    raises = [e for e in pre if e["action"] == "raise_to"]
    if len(raises) != 1:
        return False
    if raises[0]["player"] != sb:
        return False

    # BB must call after SB raise.
    raise_idx = pre.index(raises[0])
    bb_call = None
    for e in pre[raise_idx + 1 :]:
        if e["action"] == "raise_to":
            return False
        if e["player"] == bb and e["action"] == "calls":
            bb_call = e
            break
    return bb_call is not None


def get_check_then_agg_action(actions, defender, aggressor):
    first_def = next((e for e in actions if e["player"] == defender), None)
    if not first_def or first_def["action"] != "checks":
        return None, None
    idx = actions.index(first_def)
    agg_action = next((e for e in actions[idx + 1 :] if e["player"] == aggressor), None)
    return first_def, agg_action


def get_response_after_bet(actions, bettor, responder):
    bet_idx = None
    for i, e in enumerate(actions):
        if e["player"] == bettor and e["action"] == "bets":
            bet_idx = i
            break
    if bet_idx is None:
        return None
    return next((e for e in actions[bet_idx + 1 :] if e["player"] == responder), None)


def calc_srp_barrel_stats(hands):
    stats = defaultdict(
        lambda: {
            "srp_hands": 0,
            "cbet_opp": 0,
            "cbet": 0,
            "db_opp": 0,
            "double_barrel": 0,
            "tb_opp": 0,
            "triple_barrel": 0,
            "face_cbet": 0,
            "fold_vs_cbet": 0,
            "face_db": 0,
            "fold_vs_db": 0,
            "face_tb": 0,
            "fold_vs_tb": 0,
        }
    )

    for hand in hands:
        by_street = get_street_actions(hand)
        if not is_srp(hand, by_street):
            continue

        aggressor = hand["sb_player"]
        defender = hand["bb_player"]

        stats[aggressor]["srp_hands"] += 1
        # Ensure defender appears in output even if never SB.
        _ = stats[defender]

        # Flop c-bet
        _, agg_flop_action = get_check_then_agg_action(
            by_street["flop"], defender, aggressor
        )
        cbet_done = False
        if agg_flop_action is not None:
            stats[aggressor]["cbet_opp"] += 1
            if agg_flop_action["action"] == "bets":
                cbet_done = True
                stats[aggressor]["cbet"] += 1
                resp = get_response_after_bet(by_street["flop"], aggressor, defender)
                if resp is not None:
                    stats[defender]["face_cbet"] += 1
                    if resp["action"] == "folds":
                        stats[defender]["fold_vs_cbet"] += 1

        # Turn double barrel (conditional on flop c-bet)
        db_done = False
        if cbet_done and by_street["turn"]:
            _, agg_turn_action = get_check_then_agg_action(
                by_street["turn"], defender, aggressor
            )
            if agg_turn_action is not None:
                stats[aggressor]["db_opp"] += 1
                if agg_turn_action["action"] == "bets":
                    db_done = True
                    stats[aggressor]["double_barrel"] += 1
                    resp = get_response_after_bet(by_street["turn"], aggressor, defender)
                    if resp is not None:
                        stats[defender]["face_db"] += 1
                        if resp["action"] == "folds":
                            stats[defender]["fold_vs_db"] += 1

        # River triple barrel (conditional on turn double barrel)
        if db_done and by_street["river"]:
            _, agg_river_action = get_check_then_agg_action(
                by_street["river"], defender, aggressor
            )
            if agg_river_action is not None:
                stats[aggressor]["tb_opp"] += 1
                if agg_river_action["action"] == "bets":
                    stats[aggressor]["triple_barrel"] += 1
                    resp = get_response_after_bet(by_street["river"], aggressor, defender)
                    if resp is not None:
                        stats[defender]["face_tb"] += 1
                        if resp["action"] == "folds":
                            stats[defender]["fold_vs_tb"] += 1

    return stats


def pct(num, den):
    return f"{(num / den * 100.0):.2f}%" if den else "NA"


def main():
    parser = argparse.ArgumentParser(description="SRP barrel/fold frequency stats by player.")
    parser.add_argument(
        "structured_jsonl",
        nargs="?",
        default=str(Path("intermediate") / "poker_now_structured_actions.jsonl"),
        help="Path to structured actions JSONL",
    )
    args = parser.parse_args()

    hands = load_hands(Path(args.structured_jsonl))
    stats = calc_srp_barrel_stats(hands)

    print("SRP barrel stats by player:")
    for player in sorted(stats.keys()):
        s = stats[player]
        print(f"- {player}")
        print(f"  srp_hands={s['srp_hands']}")
        print(
            f"  cbet_freq={s['cbet']}/{s['cbet_opp']} ({pct(s['cbet'], s['cbet_opp'])})"
        )
        print(
            f"  double_barrel_freq={s['double_barrel']}/{s['db_opp']} ({pct(s['double_barrel'], s['db_opp'])})"
        )
        print(
            f"  triple_barrel_freq={s['triple_barrel']}/{s['tb_opp']} ({pct(s['triple_barrel'], s['tb_opp'])})"
        )
        print(
            f"  fold_vs_cbet={s['fold_vs_cbet']}/{s['face_cbet']} ({pct(s['fold_vs_cbet'], s['face_cbet'])})"
        )
        print(
            f"  fold_vs_double_barrel={s['fold_vs_db']}/{s['face_db']} ({pct(s['fold_vs_db'], s['face_db'])})"
        )
        print(
            f"  fold_vs_triple_barrel={s['fold_vs_tb']}/{s['face_tb']} ({pct(s['fold_vs_tb'], s['face_tb'])})"
        )


if __name__ == "__main__":
    main()
