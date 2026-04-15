# PokerNow Hand History Analyzer

A tool for analyzing No-Limit Texas Hold'em hand histories exported from [PokerNow](https://pokernow.club/).

## Overview

PokerNow exports game logs as CSV files containing hand-by-hand records. This tool parses those logs and produces various statistics:

- **Pot type classification**: SRP (Single Raise Pot), 3BP, 4BP, 5BP, etc.
- **Barrel statistics**: C-bet, double barrel, and triple barrel frequencies
- **Action line analysis**: Frequency of different play patterns
- **Profit tracking**: Per-player profits by hand and by action category

## Usage

Execute all analyses in one command:

```bash
./run_all.sh input/your_pokernow_log.csv
```

This generates three output files:

- `output/pot_types.txt` - Pot type counts and player profits
- `output/srp_barrels.txt` - SRP-specific barrel statistics
- `output/action_lines.txt` - Action line frequencies by player

## Directory Structure

```
.
├── input/          # Place your CSV files here
├── intermediate/  # Parsed JSONL data (auto-generated)
├── output/         # Final statistics
├── src/            # Python source code
└── run_all.sh      # Entry point script
```

## Action Line Format

`{pot_type}:{flop_actions}[|{turn_actions}][|{river_actions}]`

- Codes: F=Fold, X=Check, C=Call, B=Bet, R=Raise
- `|` separates streets
- `pre:F` = folded preflop (no flop)

Examples:
- `SRP:XBF` = SB bets, BB folds
- `SRP:XX|BC|XX` = check-check, then bet-call, then check-check

## Requirements

- Python 3.9+