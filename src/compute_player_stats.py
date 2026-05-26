#!/usr/bin/env python3
"""
Compute per-player poker statistics from structured PokerNow JSONL.

Reads the structured actions JSONL (output of process_pokernow_csv.py),
reconstructs hands, and computes all 17 stats defined in docs/stat_def.md.
"""

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

# ── Position lookup (§3.2) ──────────────────────────────────────────────

POSITIONS = {
    2: ["BTN/SB", "BB"],
    3: ["BTN", "SB", "BB"],
    4: ["BTN", "SB", "BB", "CO/UTG"],
    5: ["BTN", "SB", "BB", "UTG", "CO"],
    6: ["BTN", "SB", "BB", "UTG", "MP/HJ", "CO"],
    7: ["BTN", "SB", "BB", "UTG", "UTG+1", "MP", "CO/HJ"],
    8: ["BTN", "SB", "BB", "UTG", "UTG+1", "MP", "HJ", "CO"],
    9: ["BTN", "SB", "BB", "UTG", "UTG+1", "UTG+2", "MP", "HJ", "CO"],
}


def assign_positions(seats, dealer, n):
    """Return {player_name: position_label} for a hand."""
    if n not in POSITIONS:
        return {}
    labels = POSITIONS[n]
    sorted_seats = sorted(seats.items(), key=lambda x: x[1])  # (player, seat_num)
    try:
        dealer_idx = next(i for i, (p, _) in enumerate(sorted_seats) if p == dealer)
    except StopIteration:
        return {}
    result = {}
    for i, (player, _) in enumerate(sorted_seats):
        offset = (i - dealer_idx) % n
        ccw_idx = (-offset) % n
        result[player] = labels[ccw_idx]
    return result


def is_steal_position(label):
    """Check if position label represents a steal position (CO, BTN, SB)."""
    if "BB" in label and "SB" not in label:
        return False
    return "CO" in label or "BTN" in label or "SB" in label


# ── Stats accumulator ────────────────────────────────────────────────────

@dataclass
class PlayerStats:
    hands: int = 0
    vpip: int = 0
    pfr: int = 0
    af_bets_raises: int = 0
    af_calls: int = 0
    cbet_opp: int = 0
    cbet_made: int = 0
    db_opp: int = 0
    db_made: int = 0
    tb_opp: int = 0
    tb_made: int = 0
    threebet_opp: int = 0
    threebet_made: int = 0
    fourbet_opp: int = 0
    fourbet_made: int = 0
    face_cbet: int = 0
    fold_to_cbet: int = 0
    face_db: int = 0
    fold_to_db: int = 0
    face_tb: int = 0
    fold_to_tb: int = 0
    open_raise_face_3b: int = 0
    fold_to_3b: int = 0
    saw_flop_with_money: int = 0
    went_to_showdown: int = 0
    won_at_showdown: int = 0
    won_when_saw_flop: int = 0
    steal_opp: int = 0
    steal_raise: int = 0


# ── Name normalization ──────────────────────────────────────────────────

def load_aliases(path):
    """Load alias map from JSON file. Returns {raw_name: canonical_name}."""
    if path is None:
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize(name, alias_map):
    """Two-tier normalization: alias map first, then strip session ID."""
    if not name:
        return name
    if name in alias_map:
        return alias_map[name]
    return name.split("@", 1)[0].strip()


# ── IO ───────────────────────────────────────────────────────────────────

def load_hands(path, alias_map=None):
    """Group events by hand_no, return sorted list of hand dicts.
    Normalizes all player names through the alias map."""
    if alias_map is None:
        alias_map = {}
    by_hand = defaultdict(list)
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            # Normalize player names in the event
            if e.get("player"):
                e["player"] = normalize(e["player"], alias_map)
            by_hand[e["hand_no"]].append(e)

    hands = []
    for hand_no in sorted(by_hand.keys()):
        events = sorted(by_hand[hand_no], key=lambda x: x["seq_in_hand"])
        first = events[0]
        hands.append(
            {
                "hand_no": hand_no,
                "hand_id": first["hand_id"],
                "dealer": normalize(first["dealer"], alias_map),
                "sb_player": normalize(first["sb_player"], alias_map),
                "bb_player": normalize(first["bb_player"], alias_map),
                "all_players": [normalize(p, alias_map) for p in first["all_players"]],
                "start_stacks": {
                    normalize(p, alias_map): v
                    for p, v in first.get("start_stacks", {}).items()
                },
                "seats": {
                    normalize(p, alias_map): v
                    for p, v in first.get("seats", {}).items()
                },
                "events": events,
            }
        )
    return hands
    """Group events by hand_no, return sorted list of hand dicts."""
    by_hand = defaultdict(list)
    with open(path, "r", encoding="utf-8") as f:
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
                "dealer": first["dealer"],
                "sb_player": first["sb_player"],
                "bb_player": first["bb_player"],
                "all_players": first["all_players"],
                "start_stacks": first.get("start_stacks", {}),
                "seats": first.get("seats", {}),
                "events": events,
            }
        )
    return hands


# ── Core stat computation ────────────────────────────────────────────────

def process_hand(hand, stats):
    """Compute all stats for one hand, updating per-player accumulators."""
    dealer = hand["dealer"]
    sb = hand["sb_player"]
    bb = hand["bb_player"]
    all_players = hand["all_players"]
    n_players = len(all_players)
    start_stacks = hand["start_stacks"]
    seats = hand["seats"]

    # Positions
    positions = assign_positions(seats, dealer, n_players)

    # Per-hand state
    for p in all_players:
        if p not in stats:
            stats[p] = PlayerStats()
        stats[p].hands += 1

    # ── Preflop tracking ──
    betting_level = 1
    open_raiser = None
    pfa = None  # last raiser = Preflop Aggressor
    no_voluntary_yet = True
    has_vpip = set()
    has_pfr = set()
    had_3b_opp = set()
    had_4b_opp = set()

    # ── Money tracking ──
    committed_round = defaultdict(int)
    contributed = defaultdict(int)
    returned = defaultdict(int)
    collected = defaultdict(int)
    remaining = dict(start_stacks)

    # ── Active & all-in ──
    active = set(all_players)
    allin_players = set()

    # ── Street tracking ──
    current_street = "preflop"
    flop_reached = False
    turn_reached = False
    river_reached = False
    hand_ended = False

    # ── Barrel tracking ──
    cbet_made = False
    db_made = False
    tb_made = False

    # Per-street PFA actions
    street_pfa_bet = {s: False for s in ("flop", "turn", "river")}
    street_donk = {s: False for s in ("flop", "turn", "river")}
    street_pfa_acted = {s: False for s in ("flop", "turn", "river")}
    street_first_bettor = {s: None for s in ("flop", "turn", "river")}

    # Barrel face/fold tracking
    players_faced_cbet = set()
    players_faced_db = set()
    players_faced_tb = set()
    players_folded_to_cbet = set()
    players_folded_to_db = set()
    players_folded_to_tb = set()

    # ── Showdown ──
    showdown = False
    showdown_players = set()

    # ── Process events ──
    for event in hand["events"]:
        kind = event.get("kind")

        # Street transitions
        if kind == "street_start":
            committed_round = defaultdict(int)
            current_street = event["street"]
            if current_street == "flop":
                flop_reached = True
            elif current_street == "turn":
                turn_reached = True
            elif current_street == "river":
                river_reached = True
            continue

        if kind == "post_blind":
            p = event["player"]
            amt = event["amount"]
            committed_round[p] += amt
            contributed[p] += amt
            remaining[p] -= amt
            if remaining[p] <= 0:
                allin_players.add(p)
            continue

        if kind == "show_card":
            # Track that a player showed cards (for showdown detection)
            # The player name is embedded in the raw entry
            showdown_players.add(event.get("player", ""))
            continue

        if kind == "action":
            p = event["player"]
            act = event["action"]
            amt = event["amount"] if event["amount"] is not None else 0
            street = current_street

            # Update money
            if act in ("calls", "raise_to", "bets"):
                delta = max(0, amt - committed_round[p])
                committed_round[p] += delta
                contributed[p] += delta
                remaining[p] -= delta
                if remaining[p] <= 0:
                    allin_players.add(p)

            # ── Preflop ──
            if street == "preflop":
                level_before = betting_level

                # 3B opportunity (facing single raise, not yet acted voluntarily)
                if level_before == 2 and p != open_raiser and p not in had_3b_opp:
                    had_3b_opp.add(p)
                    stats[p].threebet_opp += 1
                    if act == "raise_to":
                        stats[p].threebet_made += 1

                # 4B opportunity (facing 3-bet)
                if level_before == 3 and p not in had_4b_opp:
                    had_4b_opp.add(p)
                    stats[p].fourbet_opp += 1
                    if act == "raise_to":
                        stats[p].fourbet_made += 1

                # F3 opportunity (open-raiser facing 3-bet)
                if level_before == 3 and p == open_raiser and open_raiser is not None:
                    stats[p].open_raise_face_3b += 1
                    if act == "folds":
                        stats[p].fold_to_3b += 1

                # Steal opportunity
                pos = positions.get(p, "")
                if no_voluntary_yet and is_steal_position(pos):
                    stats[p].steal_opp += 1
                    if act == "raise_to":
                        stats[p].steal_raise += 1

                # VPIP / PFR
                if act in ("calls", "raise_to"):
                    has_vpip.add(p)
                    no_voluntary_yet = False

                if act == "raise_to":
                    has_pfr.add(p)
                    betting_level += 1
                    pfa = p
                    if open_raiser is None:
                        open_raiser = p

                if act == "folds":
                    active.discard(p)

            # ── Postflop ──
            else:
                # AF tracking
                if act in ("bets", "raise_to"):
                    stats[p].af_bets_raises += 1
                elif act == "calls":
                    stats[p].af_calls += 1

                if act == "folds":
                    active.discard(p)

                # Barrel tracking
                if street in ("flop", "turn", "river"):
                    _s = street

                    # Detect donk bet (non-PFA bets before PFA acts)
                    if p != pfa and act == "bets" and not street_pfa_acted[_s]:
                        street_donk[_s] = True
                        street_first_bettor[_s] = p

                    # PFA actions
                    if p == pfa:
                        street_pfa_acted[_s] = True
                        if act == "bets" and street_first_bettor[_s] is None:
                            street_pfa_bet[_s] = True
                            street_first_bettor[_s] = pfa

                    # After PFA bets, track who faces/folds
                    if street_pfa_bet[_s] and p != pfa:
                        if _s == "flop" and p not in allin_players:
                            players_faced_cbet.add(p)
                            if act == "folds":
                                players_folded_to_cbet.add(p)
                        elif _s == "turn" and p in (players_faced_cbet - players_folded_to_cbet):
                            if p not in allin_players:
                                players_faced_db.add(p)
                                if act == "folds":
                                    players_folded_to_db.add(p)
                        elif _s == "river" and p in (players_faced_db - players_folded_to_db):
                            if p not in allin_players:
                                players_faced_tb.add(p)
                                if act == "folds":
                                    players_folded_to_tb.add(p)

            continue

        if kind == "uncalled_return":
            returned[event["player"]] += int(event["amount"])
            continue

        if kind == "collected":
            collected[event["player"]] += int(event["amount"])
            # Showdown detection: "with" in raw entry means cards were shown
            if " with " in event.get("raw", ""):
                showdown = True
            continue

    # ── Post-hand: compute derived stats ──

    # If no explicit showdown from collected, check show_card events
    if not showdown and len(showdown_players) >= 2:
        showdown = True

    # Active players at end = didn't fold
    players_at_end = active  # already removed folders

    # Per-player profit
    profits = {}
    for p in all_players:
        profits[p] = -contributed[p] + returned[p] + collected[p]

    # VPIP / PFR (numerator already counted; denominator = hands)
    for p in has_vpip:
        stats[p].vpip += 1
    for p in has_pfr:
        stats[p].pfr += 1

    # Barrel stats (opportunities determined from flags)
    if flop_reached and pfa is not None and pfa in active:
        if not street_donk["flop"]:
            stats[pfa].cbet_opp += 1
            if street_pfa_bet["flop"]:
                stats[pfa].cbet_made += 1
                cbet_made = True
                # FC: all non-PFA active players faced cbet
                for p in players_faced_cbet:
                    if p not in allin_players:
                        stats[p].face_cbet += 1
                        if p in players_folded_to_cbet:
                            stats[p].fold_to_cbet += 1

    if cbet_made and turn_reached and pfa is not None and pfa in active:
        if not street_donk["turn"]:
            stats[pfa].db_opp += 1
            if street_pfa_bet["turn"]:
                stats[pfa].db_made += 1
                db_made = True
                for p in players_faced_db:
                    if p not in allin_players:
                        stats[p].face_db += 1
                        if p in players_folded_to_db:
                            stats[p].fold_to_db += 1

    if db_made and river_reached and pfa is not None and pfa in active:
        if not street_donk["river"]:
            stats[pfa].tb_opp += 1
            if street_pfa_bet["river"]:
                stats[pfa].tb_made += 1
                tb_made = True
                for p in players_faced_tb:
                    if p not in allin_players:
                        stats[p].face_tb += 1
                        if p in players_folded_to_tb:
                            stats[p].fold_to_tb += 1

    # WTSD / WWSF / W$SD
    # "Saw flop with money behind": player saw flop, has chips after last flop action,
    # and at least one other active player is not all-in.
    saw_flop = {p for p in all_players if p in active or p in allin_players}
    saw_flop = {p for p in saw_flop if flop_reached}

    # Money behind after flop: not all-in on/before flop
    # (A player who went all-in ON the flop has no money behind after flop)
    players_money_behind = set()
    for p in saw_flop:
        if p not in allin_players:
            # Has chips left AND another non-allin opponent exists
            # Check remaining after flop: if remaining[p] > 0 after last flop action
            # Since allin_players tracks anyone whose remaining hit 0,
            # being NOT in allin_players means remaining > 0
            active_not_allin = {q for q in active if q not in allin_players}
            if len(active_not_allin) > 1 or (p in active_not_allin and len(active_not_allin) >= 1):
                players_money_behind.add(p)

    # Actually, the check should be simpler: did the player have chips after their
    # last flop action, AND is there at least one opponent not all-in?
    # remaining[p] tracks current chips. But this includes post-flop actions.
    # Let me use a different approach: track whether player was all-in DURING the flop.

    # Let me reconsider. The "money behind" check is about seeing flop WITH money remaining.
    # A player who is all-in (remaining == 0) by the end of the flop has no money behind.

    for p in saw_flop:
        if p not in allin_players and remaining.get(p, 0) > 0:
            # Also need at least one other opponent with money
            others_with_money = [
                q for q in active
                if q != p and q not in allin_players and remaining.get(q, 0) > 0
            ]
            if others_with_money:
                players_money_behind.add(p)

    for p in players_money_behind:
        stats[p].saw_flop_with_money += 1
        if profits.get(p, 0) > 0:
            stats[p].won_when_saw_flop += 1

    # WTSD
    if showdown:
        showdown_set = active.copy()  # all players who didn't fold
        for p in showdown_set:
            if p in players_money_behind:
                stats[p].went_to_showdown += 1
                if profits.get(p, 0) > 0:
                    stats[p].won_at_showdown += 1


# ── Formatting ───────────────────────────────────────────────────────────

def pct(num, den):
    if den == 0:
        return "NA"
    return f"{(num / den * 100):.2f}%"


def ratio(num, den):
    if den == 0:
        return "∞" if num > 0 else "NA"
    return f"{(num / den):.2f}"


def format_stats(stats):
    """Return formatted report string."""
    lines = []
    for player in sorted(stats.keys()):
        s = stats[player]
        lines.append(f"Player: {player}")
        lines.append(f"  {'H':5s}  {s.hands}")
        lines.append(f"  {'VPIP':5s} {pct(s.vpip, s.hands):>7s}  ({s.vpip}/{s.hands})")
        lines.append(f"  {'PFR':5s}  {pct(s.pfr, s.hands):>7s}  ({s.pfr}/{s.hands})")
        lines.append(f"  {'AF':5s}   {ratio(s.af_bets_raises, s.af_calls):>7s}  ({s.af_bets_raises}B+R / {s.af_calls}C)")
        lines.append(f"  {'CB':5s}   {pct(s.cbet_made, s.cbet_opp):>7s}  ({s.cbet_made}/{s.cbet_opp})")
        lines.append(f"  {'2B':5s}   {pct(s.db_made, s.db_opp):>7s}  ({s.db_made}/{s.db_opp})")
        lines.append(f"  {'3Ba':5s}  {pct(s.tb_made, s.tb_opp):>7s}  ({s.tb_made}/{s.tb_opp})")
        lines.append(f"  {'3B':5s}   {pct(s.threebet_made, s.threebet_opp):>7s}  ({s.threebet_made}/{s.threebet_opp})")
        lines.append(f"  {'4B':5s}   {pct(s.fourbet_made, s.fourbet_opp):>7s}  ({s.fourbet_made}/{s.fourbet_opp})")
        lines.append(f"  {'FC':5s}   {pct(s.fold_to_cbet, s.face_cbet):>7s}  ({s.fold_to_cbet}/{s.face_cbet})")
        lines.append(f"  {'F2B':5s}  {pct(s.fold_to_db, s.face_db):>7s}  ({s.fold_to_db}/{s.face_db})")
        lines.append(f"  {'F3B':5s}  {pct(s.fold_to_tb, s.face_tb):>7s}  ({s.fold_to_tb}/{s.face_tb})")
        lines.append(f"  {'F3':5s}   {pct(s.fold_to_3b, s.open_raise_face_3b):>7s}  ({s.fold_to_3b}/{s.open_raise_face_3b})")
        lines.append(f"  {'WTSD':5s} {pct(s.went_to_showdown, s.saw_flop_with_money):>7s}  ({s.went_to_showdown}/{s.saw_flop_with_money})")
        lines.append(f"  {'W$SD':5s} {pct(s.won_at_showdown, s.went_to_showdown):>7s}  ({s.won_at_showdown}/{s.went_to_showdown})")
        lines.append(f"  {'WWSF':5s} {pct(s.won_when_saw_flop, s.saw_flop_with_money):>7s}  ({s.won_when_saw_flop}/{s.saw_flop_with_money})")
        lines.append(f"  {'ATS':5s}  {pct(s.steal_raise, s.steal_opp):>7s}  ({s.steal_raise}/{s.steal_opp})")
        lines.append("")
    return "\n".join(lines)


# ── Main ─────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Compute per-player poker statistics from structured JSONL."
    )
    parser.add_argument(
        "structured_jsonl",
        nargs="?",
        default=str(Path("intermediate") / "poker_now_structured_actions.jsonl"),
        help="Path to structured actions JSONL",
    )
    parser.add_argument(
        "-a",
        "--aliases",
        default=None,
        help="Path to alias JSON file mapping raw names to canonical names",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Output file path (default: stdout)",
    )
    args = parser.parse_args()

    alias_map = load_aliases(args.aliases) if args.aliases else {}
    hands = load_hands(Path(args.structured_jsonl), alias_map)
    stats = {}

    for hand in hands:
        process_hand(hand, stats)

    report = format_stats(stats)

    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"output={args.output}")
    else:
        print(report)


if __name__ == "__main__":
    main()