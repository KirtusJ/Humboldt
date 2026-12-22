#!/bin/sh
# Compares programs/er01.hb with the two checkers it replaces.
# usage: tests/emperor/run.sh EMPEROR SPLENDIDA HUDDLE [SECONDS]
set -e
cd "$(dirname "$0")/../.."
[ $# -ge 3 ] || { sed -n 2,3p "$0"; exit 2; }
work=$(mktemp -d)
r="rustc --edition 2021 -O --cap-lints allow"
$r --crate-type rlib --crate-name humboldt core/src/lib.rs -o "$work/libhumboldt.rlib"
$r --crate-type rlib --crate-name splendida "$2/src/lib.rs" -o "$work/libsplendida.rlib"
$r --crate-type rlib --crate-name emperor_fold "$1/languages/x86-64/fold/src/lib.rs" -o "$work/libemperor_fold.rlib"
$r tests/emperor/agree.rs -L "$work" --extern humboldt="$work/libhumboldt.rlib" --extern splendida="$work/libsplendida.rlib" --extern emperor_fold="$work/libemperor_fold.rlib" -o "$work/agree"
"$work/agree" programs/er01.hb "$1/languages/x86-64/fold/synthesis/programs" "$3/programs" "${4:-60}"
