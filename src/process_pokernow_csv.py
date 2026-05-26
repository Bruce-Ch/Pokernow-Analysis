#!/usr/bin/env python3
import argparse
import csv
import json
import re
from pathlib import Path


START_RE = re.compile(
    r"-- starting hand #(\d+) \(id: ([^)]+)\).*\(dealer:\s*\"(.+?)\"\)"
)
PLAYER_ACTION_RE = re.compile(
    r'^"(?P<player>.+?)" (?P<action>folds|checks|calls|bets|raises to)(?: (?P<amount>\d+))?(?: .*)?$'
)
POST_RE = re.compile(
    r'^"(?P<player>.+?)" posts a (?P<blind>small|big) blind of (?P<amount>\d+)$'
)
FLOP_RE = re.compile(r"^Flop:\s+\[(.+)\]$")
TURN_RE = re.compile(r"^Turn:\s+(.+) \[(.+)\]$")
RIVER_RE = re.compile(r"^River:\s+(.+) \[(.+)\]$")
STACK_SEGMENT_RE = re.compile(r'#(\d+)\s+"(.+?)"\s+\((\d+)\)')
UNCALLED_RE = re.compile(r'^Uncalled bet of (\d+) returned to "(.+?)"$')
SHOW_CARD_RE = re.compile(r'^"(.+?)" shows a ')
COLLECTED_RE = re.compile(r'^"(.+?)" collected (\d+) from pot(?:.*)$')


def parse_hands(csv_path: Path):
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Source CSV is reverse-ordered; rebuild chronologically.
    rows.sort(key=lambda r: int(r["order"]))

    hands = []
    current = None

    for row in rows:
        entry = row["entry"]
        ts = row["at"]
        order = int(row["order"])

        m_start = START_RE.search(entry)
        if m_start:
            if current is not None:
                hands.append(current)
            current = {
                "hand_no": int(m_start.group(1)),
                "hand_id": m_start.group(2),
                "dealer": m_start.group(3),
                "start_at": ts,
                "events": [],
                "sb_player": None,
                "bb_player": None,
                "start_stacks": {},
                "seats": {},
            }
            continue

        if current is None:
            continue

        if entry.startswith("-- ending hand") or entry.startswith("The admin "):
            continue

        if " shows a " in entry:
            m_show = SHOW_CARD_RE.match(entry)
            event = {
                "at": ts,
                "order": order,
                "raw": entry,
                "kind": "show_card",
                "player": m_show.group(1) if m_show else "",
            }
            current["events"].append(event)
            continue

        # Detect player-stacks line by looking for the pattern.
        if entry.startswith("Player stacks:"):
            segments = STACK_SEGMENT_RE.findall(entry)
            for seat_str, name, chips_str in segments:
                seat = int(seat_str)
                current["seats"][name] = seat
                current["start_stacks"][name] = int(chips_str)
            continue

        event = {"at": ts, "order": order, "raw": entry}

        m_post = POST_RE.match(entry)
        if m_post:
            blind = m_post.group("blind")
            player = m_post.group("player")
            event.update(
                {
                    "kind": "post_blind",
                    "player": player,
                    "action": f"post_{blind}_blind",
                    "amount": int(m_post.group("amount")),
                    "street": "preflop",
                }
            )
            if blind == "small":
                current["sb_player"] = player
            else:
                current["bb_player"] = player
            current["events"].append(event)
            continue

        m_flop = FLOP_RE.match(entry)
        if m_flop:
            board = [card.strip() for card in m_flop.group(1).split(",")]
            event.update({"kind": "street_start", "street": "flop", "board": board})
            current["events"].append(event)
            continue

        m_turn = TURN_RE.match(entry)
        if m_turn:
            prev = [card.strip() for card in m_turn.group(1).split(",")]
            card = m_turn.group(2).strip()
            event.update(
                {"kind": "street_start", "street": "turn", "board": prev + [card]}
            )
            current["events"].append(event)
            continue

        m_river = RIVER_RE.match(entry)
        if m_river:
            prev = [card.strip() for card in m_river.group(1).split(",")]
            card = m_river.group(2).strip()
            event.update(
                {"kind": "street_start", "street": "river", "board": prev + [card]}
            )
            current["events"].append(event)
            continue

        m_action = PLAYER_ACTION_RE.match(entry)
        if m_action:
            action = m_action.group("action")
            event.update(
                {
                    "kind": "action",
                    "player": m_action.group("player"),
                    "action": "raise_to" if action == "raises to" else action,
                    "amount": int(m_action.group("amount"))
                    if m_action.group("amount")
                    else None,
                }
            )
            current["events"].append(event)
            continue

        m_uncalled = UNCALLED_RE.match(entry)
        if m_uncalled:
            amount, player = m_uncalled.groups()
            event.update(
                {
                    "kind": "uncalled_return",
                    "player": player,
                    "action": "uncalled_return",
                    "amount": int(amount),
                }
            )
            current["events"].append(event)
            continue

        m_collected = COLLECTED_RE.match(entry)
        if m_collected:
            player, amount = m_collected.groups()
            event.update(
                {
                    "kind": "collected",
                    "player": player,
                    "action": "collected",
                    "amount": int(amount),
                }
            )
            current["events"].append(event)

    if current is not None:
        hands.append(current)

    return hands


def to_structured_actions(hands):
    structured_actions = []
    for hand in hands:
        street = "preflop"
        seq_in_hand = 0
        all_players = list(hand["start_stacks"].keys())
        for event in hand["events"]:
            if event["kind"] == "street_start":
                street = event["street"]
            out = dict(event)
            out["street"] = out.get("street", street)
            out["hand_no"] = hand["hand_no"]
            out["hand_id"] = hand["hand_id"]
            out["dealer"] = hand["dealer"]
            out["sb_player"] = hand["sb_player"]
            out["bb_player"] = hand["bb_player"]
            out["start_stacks"] = dict(hand.get("start_stacks", {}))
            out["seats"] = dict(hand.get("seats", {}))
            out["all_players"] = all_players
            out["seq_in_hand"] = seq_in_hand
            seq_in_hand += 1
            structured_actions.append(out)
    return structured_actions


def main():
    parser = argparse.ArgumentParser(
        description="Convert PokerNow reverse log CSV into structured JSONL actions."
    )
    parser.add_argument("input_csv", help="Path to PokerNow log CSV")
    parser.add_argument(
        "-o",
        "--output",
        default=str(Path("intermediate") / "poker_now_structured_actions.jsonl"),
        help="Output JSONL path",
    )
    args = parser.parse_args()

    hands = parse_hands(Path(args.input_csv))
    structured_actions = to_structured_actions(hands)

    output_path = Path(args.output)
    with output_path.open("w", encoding="utf-8") as f:
        for event in structured_actions:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    print(f"hands={len(hands)}")
    print(f"events={len(structured_actions)}")
    print(f"output={output_path}")


if __name__ == "__main__":
    main()