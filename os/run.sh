#!/bin/sh
# Builds Humboldt OS if it is not built yet, and starts it in QEMU. Works on Linux.
#   sh run.sh          emulated: slower, and the way it was tested
#   sh run.sh fast     with the processor of this computer (KVM). Not tested
#   sh run.sh new      builds it again first. What was stored on its disk is lost
# It needs QEMU and its UEFI firmware. Debian and Ubuntu: apt install qemu-system-x86 ovmf
set -e
cd "$(dirname "$0")"
[ "$1" != new ] || rm -f humboldt.img
if [ ! -f humboldt.img ]; then
    echo "Humboldt builds the system. This takes about ten seconds."
    chmod +x ../humboldt
    ../humboldt run build.txt system.txt --read . --allow programs --allow log --memory 2000000000 --steps 1000000000000 --output humboldt.img
fi
for p in /usr/share/OVMF/OVMF_CODE_4M.fd:/usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_CODE.fd:/usr/share/OVMF/OVMF_VARS.fd /usr/share/edk2/x64/OVMF_CODE.4m.fd:/usr/share/edk2/x64/OVMF_VARS.4m.fd \
    /usr/share/edk2/ovmf/OVMF_CODE.fd:/usr/share/edk2/ovmf/OVMF_VARS.fd /usr/share/qemu/edk2-x86_64-code.fd:/usr/share/qemu/edk2-i386-vars.fd; do
    if [ -f "${p%:*}" ] && [ -f "${p#*:}" ]; then code=${p%:*} vars=${p#*:}; break; fi
done
[ -n "$code" ] || { echo "The UEFI firmware for QEMU was not found. Its package is often called ovmf or edk2-ovmf."; exit 1; }
[ -f firmware.vars ] || cp "$vars" firmware.vars
[ "$1" = fast ] && how="-accel kvm -cpu host" || how="-accel tcg -cpu max"
exec qemu-system-x86_64 -name "Humboldt OS" -machine q35 $how -m 2048 \
    -drive if=pflash,format=raw,readonly=on,file="$code" -drive if=pflash,format=raw,file=firmware.vars \
    -drive format=raw,file=humboldt.img,if=none,id=disk -device virtio-blk-pci,drive=disk \
    -netdev user,id=net -device virtio-net-pci,netdev=net -device qemu-xhci -device usb-tablet \
    -vga none -device VGA,xres=${WIDTH:-1440},yres=${HEIGHT:-900} $MORE
