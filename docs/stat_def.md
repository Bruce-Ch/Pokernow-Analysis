# Stat Definitions

## 1. Conventions

### 1.1 Hand Lifecycle

A hand is the interval from `-- starting hand #N` to (and excluding) the next `-- starting hand` line in the parsed CSV. Each hand is identified by a unique `hand_no` (integer) and `hand_id` (string).

### 1.2 Players and Seats

- **Dealt**: A player is dealt into a hand if they appear in the `Player stacks:` line at the hand's start.
- **Active**: A player remains active in a hand until they fold. Players who fold are no longer active but their previous actions still count toward stats.
- **Seat number**: Each player occupies a seat (`#1`–`#10`), assigned by PokerNow. Seats are numbered clockwise.
- **Position**: A player's position is defined relative to the dealer button (see §1.5).

### 1.3 Blinds

The small blind (SB) and big blind (BB) are forced bets posted by the two players immediately clockwise from the dealer. Posting a blind is NOT a voluntary action — it does not count toward VPIP or PFR.

### 1.4 Voluntary Action

A **voluntary action** preflop is: any `calls` or `raise_to` (including `bets`) by a player. Posting blinds and folding are NOT voluntary actions.

A player who posts the BB and checks their option (i.e., no raise occurred before them) has NOT made a voluntary action. A player who posts the BB and calls a raise HAS made a voluntary action.

### 1.5 Positions

Positions are assigned relative to the dealer button (BTN), counting counter-clockwise:

| Offset from BTN | 2-handed | 3-handed | 4-handed | 5-handed | 6-handed | 7-handed | 8-handed | 9-handed |
|----------------:|----------|----------|----------|----------|----------|----------|----------|----------|
| 0 | BTN/SB | BTN | BTN | BTN | BTN | BTN | BTN | BTN |
| 1 | BB | SB | SB | SB | SB | SB | SB | SB |
| 2 | | BB | BB | BB | BB | BB | BB | BB |
| 3 | | | CO/UTG | UTG | UTG | UTG | UTG | UTG |
| 4 | | | | CO | MP/HJ | UTG+1 | UTG+1 | UTG+1 |
| 5 | | | | | CO | MP | MP | UTG+2 |
| 6 | | | | | | HJ | HJ/MP | MP |
| 7 | | | | | | CO | CO/HJ | HJ |
| 8 | | | | | | | CO | CO |

- In 2-handed play, the BTN and SB are the same seat.
- **Steal positions** (for ATS) are always CO, BTN, SB. If a position does not exist at the current table size, it is excluded.

Position assignment algorithm:
1. Extract the dealer name from the `-- starting hand` line: `(dealer: "name")`.
2. Extract all (seat_number, player_name) pairs from the `Player stacks:` line.
3. Sort occupied seats clockwise by seat number. The first occupied seat clockwise from the dealer is SB; the next is BB; the rest follow the offset table above.
4. In 2-handed play, the dealer is also SB; the other player is BB.

### 1.6 Preflop Aggressor (PFA)

The **Preflop Aggressor** is the player who made the **last** `raise_to` action preflop.

- If no raise occurred preflop, there is **no PFA** for that hand.
- In multi-way pots, the PFA may not be the first raiser — a player who 3-bets or 4-bets becomes the PFA.

### 1.7 Betting Levels

Preflop betting level starts at 1 (the BB amount). Each `raise_to` increments the level:

- Level 1: baseline (BB posted)
- Level 2: first raise (2-bet)
- Level 3: second raise (3-bet)
- Level 4: third raise (4-bet)
- ...

The **open-raiser** is the player who made the first raise (transitioning from level 1 → level 2).

### 1.8 Pot Type

Hands that reach the flop are classified by the number of preflop raises:

| Raises | Type | Description |
|--------|------|-------------|
| 0 | limped | No preflop raise; pot is limped |
| 1 | SRP | Single-raised pot |
| 2 | 3BP | 3-bet pot |
| 3 | 4BP | 4-bet pot |
| 4+ | 5BP+ | 5-bet or deeper pot |

Hands that end preflop are classified as `preflop_pot`.

### 1.9 All-in and Money Behind

- **All-in**: A player is all-in when their remaining stack is fully committed. An all-in player can no longer take further actions (bet, raise, call, or fold).
- **Money behind on street S**: After completing the player's last action on street S, the player still has chips remaining AND there exists at least one other active player who is not all-in. In other words: the hand could continue with further actions for this player.
- Checking "money behind" is used in WTSD, W$SD, and WWSF denominators (see §2.14–§2.16).

### 1.10 Donk Bet

A **donk bet** occurs when, on a postflop street, a non-PFA player bets before the PFA has acted on that street. If a donk bet occurs on the flop, the PFA has **no c-bet opportunity** for that hand. Similarly for turn and river barrels.

### 1.11 Showdown

A hand reaches **showdown** if, after the river (or after the final pre-river street where all remaining players are all-in), at least two players remain active and their cards are revealed (or could have been revealed). A player has "gone to showdown" if they are among the active players at showdown.

---

## 2. Stat Definitions

Each stat is defined with:
- **Formula**: The ratio Numerator / Denominator.
- **Plain-English**: One-line intuition.
- **Numerator**: The event being counted.
- **Denominator**: The set of opportunities.
- **Multi-way Notes**: Clarifications specific to 3+ player hands.
- **Edge Cases**: All-in, no-PFA, folded-to, split-pot, etc.

---

### 2.1 H — Hands

**Formula**: H = count of hands dealt

**Plain-English**: Total number of hands the player was dealt into (sample size). Serves as the denominator base for VPIP, PFR, 3B, 4B, and ATS.

**Numerator**: N/A (this is a raw count, not a ratio).

**Definition**: For a given player, count every hand in which the player appears in the `Player stacks:` line.

**Multi-way Notes**: None — identical for any table size.

**Edge Cases**:
- **Sit-out**: If a player sits out during a hand, they should be excluded from H for that hand if PokerNow provides a sit-out signal. Otherwise, being in the stacks line counts.

---

### 2.2 VPIP — Voluntarily Put In Pot

**Formula**: VPIP = (hands with voluntary preflop action) / H

**Plain-English**: Percentage of hands where the player voluntarily put money into the pot preflop.

**Numerator**: Hands where the player made at least one voluntary preflop action (any `calls` or `raise_to`).

**Denominator**: H (all hands dealt in, §2.1).

**Multi-way Notes**:
- Posting SB or BB is NOT voluntary.
- BB checking their option (when no raise occurred) is NOT voluntary — there is no `calls` action in the log for this.
- BB calling a raise IS voluntary — a `calls` action is logged.
- A player who posts SB then folds to a raise has NOT VPIPed (they only posted a blind and folded).
- Limping (calling the BB preflop) IS voluntary.

**Edge Cases**:
- **Straddle**: Not applicable (PokerNow does not support straddles as of current format).
- **All-in blind**: If a player cannot cover the full blind amount, treat the blind posting as a forced blind (not voluntary). The shortfall is not a separate action.

---

### 2.3 PFR — Pre-Flop Raise

**Formula**: PFR = (hands with a preflop raise) / H

**Plain-English**: Percentage of hands where the player made at least one raise preflop.

**Numerator**: Hands where the player made at least one `raise_to` action preflop.

**Denominator**: H (all hands dealt in, §2.1).

**Multi-way Notes**:
- A player who raises and later folds to a re-raise still counts for PFR (they raised).
- A player who only calls and later folds does NOT count for PFR.
- PFR is a subset of VPIP: VPIP ≥ PFR always.

**Edge Cases**:
- **Multiple raises in one hand**: Only counted once — if a player raises, gets re-raised, and re-raises again, PFR increments by 1 for that hand.

---

### 2.4 AF — Aggression Factor

**Formula**: AF = (postflop bets + postflop raises) / (postflop calls)

**Plain-English**: A measure of postflop aggression; how often a player bets/raises relative to calling.

**Numerator**: Total count of `bets` and `raise_to` actions by the player across all postflop streets (flop, turn, river) across all hands.

**Denominator**: Total count of `calls` actions by the player across all postflop streets across all hands.

**Multi-way Notes**:
- Actions are counted individually per hand — a player may bet multiple times on one street in multi-way pots (e.g., bet, get raised, re-raise).
- Checks and folds are excluded from both numerator and denominator.

**Edge Cases**:
- **Denominator = 0**: If total postflop calls = 0 and (bets+raises) > 0, display as `∞` (infinity).
- **Both zero**: If both numerator and denominator are 0, display as `N/A` (no postflop actions).

---

### 2.5 CB — Continuation Bet

**Formula**: CB = (c-bet made) / (c-bet opportunities)

**Plain-English**: Percentage of hands where the PFA bets the flop when checked to.

**Numerator**: Hands where the player is the PFA, reaches the flop, and their first action on the flop is `bets` (and no other player bet before them — i.e., they were checked to).

**Denominator**: Hands where the player is the PFA, reaches the flop, and no donk bet occurred on the flop (i.e., the player is checked to and has the opportunity to c-bet).

**Multi-way Notes**:
- The PFA is the LAST preflop raiser (§1.6). In a 3-bet pot, the 3-bettor is the PFA.
- If any non-PFA player bets the flop before the PFA acts (a donk bet, §1.10), the PFA has NO c-bet opportunity — the hand is excluded from the denominator.
- If the flop action is multi-way and all non-PFA players check to the PFA, the PFA has a c-bet opportunity. If they bet, that is a c-bet, regardless of what happens behind them (calls, folds, raises).

**Edge Cases**:
- **No PFA**: If nobody raised preflop, there is no PFA and no c-bet opportunity.
- **PFA all-in preflop**: No c-bet opportunity (no flop action possible).
- **PFA wins preflop**: If all opponents fold preflop, the PFA wins — no flop is dealt, so no c-bet opportunity.

---

### 2.6 2B — Double Barrel

**Formula**: 2B = (double barrels) / (double barrel opportunities)

**Plain-English**: Percentage of hands where the player, having c-bet the flop, also bets the turn when checked to.

**Numerator**: Hands where the player made a flop c-bet AND reaches the turn AND their first action on the turn is `bets` (checked to).

**Denominator**: Hands where the player made a flop c-bet AND reaches the turn AND no donk bet occurred on the turn.

**Multi-way Notes**:
- Same donk-bet exclusion applies: if a non-PFA bets the turn before the PFA, no double barrel opportunity.
- The opponent who called the c-bet may fold on the turn before the PFA acts — this still counts as a double barrel opportunity (the PFA was checked to).

**Edge Cases**:
- **Flop c-bet ends the hand**: If all opponents fold to the c-bet, the hand ends and no turn is dealt — no double barrel opportunity.
- **PFA all-in on flop**: No double barrel opportunity.

---

### 2.7 3Ba — Triple Barrel

**Formula**: 3Ba = (triple barrels) / (triple barrel opportunities)

**Plain-English**: Percentage of hands where the player, having double barreled the turn, also bets the river when checked to.

**Numerator**: Hands where the player made a turn double barrel AND reaches the river AND their first action on the river is `bets` (checked to).

**Denominator**: Hands where the player made a turn double barrel AND reaches the river AND no donk bet occurred on the river.

**Multi-way Notes**: Same donk-bet exclusion as §2.5 and §2.6.

**Edge Cases**:
- **Double barrel ends the hand**: If all opponents fold to the double barrel, no river — no triple barrel opportunity.
- **PFA all-in on turn**: No triple barrel opportunity.

---

### 2.8 3B — 3-Bet

**Formula**: 3B = (3-bets made) / (3-bet opportunities)

**Plain-English**: Percentage of hands where the player makes a 3-bet (second raise) when facing a single raise preflop.

**Numerator**: Hands where the player's action is `raise_to` in response to facing exactly one raise (betting level = 2, see §1.7).

**Denominator**: Hands where, at the first time the player faces preflop action with betting level = 2, they have not yet acted voluntarily in the hand. In other words:

1. It is the player's turn to act preflop.
2. Exactly one `raise_to` has occurred so far (betting level = 2).
3. The player has not yet made a voluntary action (they may have posted a blind, but not called or raised).

**Multi-way Notes**:
- Limpers do not change the betting level. If UTG limps and MP raises, the betting level is still 2 when it reaches later players.
- A player in the BB facing a single raise has a 3-bet opportunity.
- Each player gets at most one 3B opportunity per hand (the first time they face a single raise).
- If a player calls a 2-bet and someone behind 3-bets, the player now faces a 3-bet (level 3), which is a 4B opportunity — not a second 3B opportunity.

**Edge Cases**:
- **Player already raised**: If the player made the first raise (open-raiser), they have no 3B opportunity in that hand (they already used their first action to 2-bet).

---

### 2.9 4B — 4-Bet

**Formula**: 4B = (4-bets made) / (4-bet opportunities)

**Plain-English**: Percentage of hands where the player makes a 4-bet when facing a 3-bet preflop.

**Numerator**: Hands where the player's action is `raise_to` in response to facing exactly two raises (betting level = 3).

**Denominator**: Hands where, at some point preflop, the player faces betting level = 3 and makes an action (call, raise, or fold). The opportunity is counted once per hand — the first time the player faces level 3.

**Multi-way Notes**:
- As with 3B, limpers do not change the betting level; only `raise_to` counts toward the level.
- Each player gets at most one 4B opportunity per hand.

**Edge Cases**:
- **Player facing 4-bet without 3B opportunity**: If a player open-raises, then faces a 3-bet, they now have a 4B opportunity. The fact that they had no 3B opportunity is irrelevant.

---

### 2.10 FC — Fold to Continuation Bet

**Formula**: FC = (folds to c-bet) / (faced c-bet)

**Plain-English**: Percentage of hands where the player folds when facing a c-bet on the flop.

**Numerator**: Hands where the player is NOT the PFA, reaches the flop, faces a bet from the PFA (the PFA's first flop action is `bets` and was checked to), and the player's response is `folds`.

**Denominator**: Hands where the player is NOT the PFA, reaches the flop, and faces a bet from the PFA (a c-bet). The player must have chips behind to be able to fold — if all-in, excluded.

**Multi-way Notes**:
- In multi-way pots, if the PFA bets and Player X folds, it counts as FC for Player X regardless of what other players do behind.
- If Player X faces a c-bet, calls, and another player raises behind — FC is NOT incremented (Player X did not fold to the c-bet).
- If a donk bet occurs, the PFA has no c-bet opportunity, so other players never "face a c-bet" in that hand.

**Edge Cases**:
- **Player all-in on flop**: Cannot fold; excluded from denominator.
- **No PFA**: There is no c-bet to face; excluded.

---

### 2.11 F2B — Fold to Double Barrel

**Formula**: F2B = (folds to double barrel) / (faced double barrel)

**Plain-English**: Percentage of hands where the player folds when facing a double barrel on the turn.

**Numerator**: Hands where the player faced a flop c-bet and did NOT fold, reaches the turn, faces a bet from the PFA (the PFA's first turn action is `bets` and was checked to), and the player folds.

**Denominator**: Hands where the player faced a flop c-bet and did NOT fold, reaches the turn, and faces a bet from the PFA (a double barrel). The player must have chips behind.

**Multi-way Notes**:
- Only players who called (or raised) the flop c-bet and are still active on the turn can face a double barrel.
- If a donk bet occurs on the turn, no double barrel exists — excluded.

**Edge Cases**:
- **Player all-in on turn**: Cannot fold; excluded.
- **PFA doesn't double barrel**: If PFA checks or there's a donk bet, no opportunity; excluded.

---

### 2.12 F3B — Fold to Triple Barrel

**Formula**: F3B = (folds to triple barrel) / (faced triple barrel)

**Plain-English**: Percentage of hands where the player folds when facing a triple barrel on the river.

**Numerator**: Hands where the player faced a turn double barrel and did NOT fold, reaches the river, faces a bet from the PFA (the PFA's first river action is `bets` and was checked to), and the player folds.

**Denominator**: Hands where the player faced a turn double barrel and did NOT fold, reaches the river, and faces a bet from the PFA (a triple barrel). The player must have chips behind.

**Multi-way Notes**: Same cascading logic as F2B but for river.

**Edge Cases**:
- **Player all-in on river**: Cannot fold; excluded.
- **PFA doesn't triple barrel**: No opportunity; excluded.

---

### 2.13 F3 — Fold to 3-Bet

**Formula**: F3 = (folded to 3-bet) / (faced 3-bet as open-raiser)

**Plain-English**: Percentage of hands where the player who open-raised (made the first raise) folds when facing a 3-bet.

**Numerator**: Hands where the player is the open-raiser (§1.7), later faces a 3-bet (betting level reaches 3, with the player needing to respond), and the player's response is `folds`.

**Denominator**: Hands where the player is the open-raiser AND later faces a 3-bet (a re-raise to level 3) that they must respond to.

**Multi-way Notes**:
- Only the **first raiser** (open-raiser) is tracked for F3. Other players who called the open-raise and later fold to a 3-bet are NOT counted in this stat.
- If the open-raiser folds before facing a 3-bet (e.g., folds to a cold 3-bet from another player where the open-raiser has already folded to earlier action), there is no F3 opportunity — excluded.

**Edge Cases**:
- **Open-raiser is all-in**: Cannot fold; excluded from denominator.
- **Multiple re-raises**: If the open-raiser faces a 3-bet, calls, and then faces a 4-bet from another player — F3 opportunity was already consumed. The fold to the 4-bet is NOT counted as F3.

---

### 2.14 WTSD — Went To Showdown

**Formula**: WTSD = (went to showdown) / (saw flop with money behind)

**Plain-English**: Percentage of hands where the player, having seen the flop with money behind, reaches showdown.

**Numerator**: Hands where the player reaches showdown (§1.11) — i.e., the player is still active at the end of the hand and the hand reaches showdown.

**Denominator**: Hands where the player saw the flop AND had money behind after completing their last flop action (§1.9).

**Multi-way Notes**:
- "Saw the flop" means a flop was dealt and the player was active at the start of the flop.
- "Money behind after flop" means: after the player's last action on the flop, they have chips remaining AND at least one opponent is not all-in. This excludes players who were all-in by the end of flop action.

**Edge Cases**:
- **All-in preflop**: Excluded (did not see flop with money behind).
- **All-in on flop**: Excluded from denominator (no money behind after flop).
- **All-in on turn**: Included in denominator (had money behind after flop). If the hand reaches showdown, counts in numerator. If the player folds on the turn, does not count.
- **Player folds before showdown**: Does not count in numerator.

---

### 2.15 W\$SD — Won Money at Showdown

**Formula**: W\$SD = (won at showdown) / (went to showdown)

**Plain-English**: Percentage of hands where the player wins (net positive profit) at showdown.

**Numerator**: Hands counted in WTSD numerator where the player's net profit for the hand is **strictly positive** (> 0).

**Denominator**: WTSD numerator (hands where the player went to showdown, §2.14).

**Multi-way Notes**:
- In multi-way pots, a player may win a side pot but lose the main pot. If their net profit > 0, they "won at showdown." If net profit = 0 (e.g., exact split), they did NOT win.
- Profit is calculated as: `-total_contributed + total_returned + total_collected` (from §1.12 of the processing spec).

**Edge Cases**:
- **Split pot**: If two players split and net profit = 0, this does NOT count as winning.
- **Net profit < 0 at showdown**: This can happen in multi-way pots if a player wins a small side pot but contributed more to the main pot. Does NOT count as winning.

---

### 2.16 WWSF — Won When Saw Flop

**Formula**: WWSF = (won pot) / (saw flop with money behind)

**Plain-English**: Percentage of hands where the player wins the pot (by any means) out of hands where they saw the flop with money behind.

**Numerator**: Hands in the WTSD denominator (§2.14) where the player has **strictly positive** net profit (> 0) for the hand.

**Denominator**: Same as WTSD denominator: hands where the player saw the flop AND had money behind after completing their last flop action.

**Multi-way Notes**:
- "Winning" includes winning at showdown AND making all opponents fold on any street.
- WWSF ≥ W\$SD always, because W\$SD only counts showdown wins while WWSF counts all wins.

**Edge Cases**:
- **All-in preflop**: Excluded (did not see flop).
- **All-in on flop**: Excluded (no money behind after flop).

---

### 2.17 ATS — Attempt To Steal

**Formula**: ATS = (steal raises) / (steal opportunities)

**Plain-English**: Percentage of hands where the player attempts to steal the blinds by raising from a steal position when the action is folded to them.

**Numerator**: Hands where the player is in a steal position (CO, BTN, or SB), the action has folded to them preflop (no limps, no raises before them), and their action is `raise_to`.

**Denominator**: Hands where the player is in a steal position AND all players before them have folded (action folded to them). The player may then raise, call, or fold.

**Multi-way Notes**:
- Steal positions are fixed: CO, BTN, SB (regardless of table size; see §1.5).
- In 3-handed play, CO does not exist — only BTN and SB are steal positions.
- In 2-handed play, only BTN/SB counts (BB is never a steal position).
- "Folded to them" means no player before them made a voluntary action (no calls, no raises). SB and BB postings are not voluntary and do not invalidate the steal opportunity.

**Edge Cases**:
- **Player faces a limp**: If a player in earlier position limps, later positions have no steal opportunity — excluded from denominator.
- **Player in BB**: BB is never a steal position.
- **Player not in steal position**: Excluded from both numerator and denominator.

---

## 3. Implementation Notes

### 3.1 Parsing Dealer and Seats

The `-- starting hand` line contains `(dealer: "player_name")`. Extract this to identify the BTN.

The `Player stacks:` line contains seat numbers and player names in the format: `#N "player" (chips) | #M "player" (chips) | ...`. The number of pipe-separated segments varies by table size (2–9 players).

### 3.2 Position Assignment

```python
def assign_positions(seats: list[tuple[int, str]], dealer: str) -> dict[str, str]:
    """
    seats: sorted list of (seat_number, player_name) clockwise
    dealer: player name of the dealer/BTN
    Returns: {player_name: position_label}
    """
    n = len(seats)
    dealer_idx = next(i for i, (_, name) in enumerate(seats) if name == dealer)

    # Positions counter-clockwise from dealer:
    # offset 0=BTN, 1=SB, 2=BB, 3=UTG, ..., n-1=CO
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

    labels = POSITIONS.get(n, [...])

    result = {}
    for i, (_, name) in enumerate(seats):
        offset = (i - dealer_idx) % n  # clockwise offset from dealer
        # Counter-clockwise = reverse clockwise
        ccw_idx = (-offset) % n
        result[name] = labels[ccw_idx]
    return result
```

### 3.3 Detecting Donk Bets

For a given postflop street, a donk bet exists if:
1. There is a PFA for the hand.
2. The PFA is active on this street.
3. A non-PFA player makes a `bets` action before the PFA acts on this street.

If a donk bet occurs, the PFA has no barrel opportunity, and other players do not "face a barrel" on this street.

### 3.4 Tracking Money Behind

For each player, track their remaining stack after each street. A player "has money behind after street S" if:
- After their final action on street S, their remaining chips > 0.
- At least one other active player is not all-in after street S (the hand can still have action).

### 3.5 Determining Showdown

A hand reaches showdown if, at the end of the hand (after river or after all-in on an earlier street), at least two players remain active (have not folded). The `-- ending hand` line or the presence of `shows a` / `collected ... from pot with` entries signal showdown.

### 3.6 Betting Level Tracking

Maintain `betting_level` as an integer starting at 1. Increment by 1 on each `raise_to` action preflop. Reset after preflop. Use this to determine 3-bet and 4-bet opportunities and to identify the open-raiser (first player to raise when level = 1).