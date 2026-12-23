#!/bin/sh
# gate.bin from gate.s: a head of 16 bytes ("GATE", where the data begins, how long all of it is, 0), then the bytes.
# It needs as, ld, objcopy and nm (GNU binutils). With --check it only says whether gate.bin is what gate.s describes.
set -e
cd "$(dirname "$0")"; d=$(mktemp -d); trap 'rm -r "$d"' EXIT
as --64 gate.s -o "$d/o"
ld --no-warn-rwx-segments -z noexecstack -e 0x1000 -T gate.ld "$d/o" -o "$d/elf"
objcopy -O binary "$d/elf" "$d/bin"
number() { n=$((0x$(nm "$d/elf" | sed -n "s/^\([0-9a-f]*\) . $1\$/\1/p"))); printf '\\%03o' $((n & 255)) $((n >> 8 & 255)) $((n >> 16 & 255)) $((n >> 24 & 255)); }
{ printf 'GATE'; printf "$(number DATABASE)$(number DATAEND)\\000\\000\\000\\000"; cat "$d/bin"; } > "$d/gate"
if [ "$1" = --check ]; then cmp "$d/gate" gate.bin && echo "gate.bin is what gate.s describes"; else cp "$d/gate" gate.bin; fi
