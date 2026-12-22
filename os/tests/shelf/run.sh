#!/bin/sh
# run.sh HUMBOLDT [ROUNDS] [SEED]
set -e
cd "$(dirname "$0")"
D=$(mktemp -d); python3 make.py ../../programs/files.txt "$D/shelf.txt"; cp ../../lib/*.txt "$D/"; cp "$D/shelf.txt" "$D/shelf_.txt"
"$1" make "$D/shelf_.txt" "$D/shelf.hb" > /dev/null
cargo build --release --quiet
target/release/shelf-test "$D/shelf.hb" "${2:-300}" "${3:-1}" ${4:-0}; rm -r "$D"
