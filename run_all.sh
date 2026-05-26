#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

INPUT_CSV="${1:-}"
if [[ -z "${INPUT_CSV}" ]]; then
  echo "Usage: ./run_all.sh input/<your_log>.csv"
  exit 2
fi

mkdir -p input intermediate output

STRUCTURED="intermediate/poker_now_structured_actions.jsonl"
HAND_LINES="intermediate/poker_now_hand_action_lines.jsonl"

echo "1) Build structured actions..."
python3 "src/process_pokernow_csv.py" "$INPUT_CSV" -o "$STRUCTURED" >/dev/null

echo "2) Build hand action lines..."
python3 "src/build_hand_action_lines.py" "$INPUT_CSV" -o "$HAND_LINES" >/dev/null

echo "3) Run stats..."
python3 "src/stats_pot_types.py" "$STRUCTURED" > "output/pot_types.txt"
python3 "src/stats_srp_barrels.py" "$STRUCTURED" > "output/srp_barrels.txt"
python3 "src/stats_action_lines.py" "$HAND_LINES" > "output/action_lines.txt"

echo "4) Compute player stats..."
python3 "src/compute_player_stats.py" "$STRUCTURED" -a aliases_example.json -o "output/player_stats.txt"

echo "Done."
echo "Outputs:"
echo "  output/pot_types.txt"
echo "  output/srp_barrels.txt"
echo "  output/action_lines.txt"
echo "  output/player_stats.txt"

