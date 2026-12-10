#!/bin/sh
# Compiles the card model, runs its tests, the independent property checks (written from the law without the code; CARDS=80
# for the full set), then checks the game's engine prints exactly the same rows for the shared scenario.
set -e
cd "$(dirname "$0")/.."
FILES="calendar.ml card.ml rules.ml invariants.ml"
B=$(mktemp -d)
cp $FILES tests/test_card.ml tests/scenario.ml tests/test_random.ml tests/test_properties.ml "$B"/
(cd "$B" && ocamlc -o test_card $FILES test_card.ml && ./test_card && ocamlc -o scenario $FILES scenario.ml && ./scenario > model.txt && ocamlc -o test_random $FILES test_random.ml && ./test_random ${RUNS:-40} \
  && ocamlc -o test_properties $FILES test_properties.ml && { ./test_properties ${SEED:-1} ${CARDS:-20} > props.txt || { grep -A1 VIOLATION props.txt | head -20; tail -1 props.txt; exit 1; }; tail -1 props.txt; })
node ../game/scenario.js > "$B/game.txt"
if diff -q "$B/model.txt" "$B/game.txt" > /dev/null; then echo "scenario: game engine matches the model ($(wc -l < "$B/model.txt") lines)"; else echo "FAIL game differs from model:"; diff "$B/model.txt" "$B/game.txt" | head; exit 1; fi
(cd "$B" && cp "$OLDPWD/tests/repay.ml" . && ocamlc -o repay $FILES repay.ml && ./repay > repay_model.txt)
node ../game/repay.js > "$B/repay_game.txt"
if diff -q "$B/repay_model.txt" "$B/repay_game.txt" > /dev/null; then echo "repayment: game engine matches the model ($(wc -l < "$B/repay_model.txt") cards)"; else echo "FAIL repayment differs:"; diff "$B/repay_model.txt" "$B/repay_game.txt" | head; exit 1; fi
node ../game/test_engine.js
(cd ../game && sh build.sh >/dev/null && node test_page.js) || exit 1
