#!/bin/sh
# Links the C library and heater.c for three chip families and prints their sizes.
# usage: tests/chip/build.sh OUT
# It needs the three Rust targets below, clang and ld.lld. With LIBS set, it takes LIBS/<target>/libhumboldt_device.a instead of building it.
set -e
cd "$(dirname "$0")/../.."
[ $# = 1 ] || { sed -n 2,4p "$0"; exit 2; }
one() {
    out=$1/$2; shift; target=$1; shift
    mkdir -p "$out"
    lib=${LIBS:+$LIBS/$target/libhumboldt_device.a}
    if [ -z "$lib" ]; then
        cargo build --profile device -p humboldt-device --target "$target"
        lib=target/$target/device/libhumboldt_device.a
    fi
    c="clang $* -Oz -ffreestanding -ffunction-sections -fdata-sections -Idevice -Itests/chip"
    $c -fno-builtin -c tests/chip/runtime.c -o "$out/runtime.o"
    $c -c device/heater.c -o "$out/heater.o"
    ld.lld --gc-sections -Ttext=0x8000000 -e humboldt_run "$out/runtime.o" "$lib" -o "$out/library.elf"
    ld.lld --gc-sections -Ttext=0x8000000 -e heater_step -u heater_replace -u humboldt_run "$out/heater.o" "$out/runtime.o" "$lib" -o "$out/heater.elf"
    for f in library heater; do size "$out/$f.elf" | tail -1 | awk -v n="$target $f" '{print n ": " $1 " bytes of program memory, " $3 " of fixed RAM"}'; done
    if nm "$out/library.elf" | grep -i panic; then echo "panic code is linked in"; exit 1; fi
}
one "$1" thumbv7em-none-eabi --target=thumbv7em-none-eabi -mcpu=cortex-m4
one "$1" thumbv6m-none-eabi --target=thumbv6m-none-eabi -mcpu=cortex-m0plus
one "$1" riscv32imc-unknown-none-elf --target=riscv32 -march=rv32imc -mabi=ilp32
