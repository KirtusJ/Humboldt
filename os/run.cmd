@echo off
rem Builds Humboldt OS if it is not built yet, and starts it in QEMU. Works on Windows.
rem   run.cmd          emulated: slower, and the way it was tested
rem   run.cmd fast     with the processor of this computer (Windows Hypervisor Platform). Not tested
rem   run.cmd new      builds it again first. What was stored on its disk is lost
rem It needs QEMU from https://www.qemu.org/download/#windows
setlocal
cd /d "%~dp0"
if "%1"=="new" if exist humboldt.img del humboldt.img
if exist humboldt.img goto built
echo Humboldt builds the system. This takes about ten seconds.
..\humboldt.exe run build.txt system.txt --read . --allow programs --allow log --memory 2000000000 --steps 1000000000000 --output humboldt.img
if errorlevel 1 exit /b 1
:built
if "%QEMU%"=="" set "QEMU=%ProgramFiles%\qemu"
if not exist "%QEMU%\qemu-system-x86_64.exe" (
    echo QEMU was not found in "%QEMU%". Get it from https://www.qemu.org/download/#windows or set QEMU to its folder.
    exit /b 1
)
if not exist firmware.vars copy "%QEMU%\share\edk2-i386-vars.fd" firmware.vars >nul
set "HOW=-accel tcg -cpu max"
if "%1"=="fast" set "HOW=-accel whpx,kernel-irqchip=off"
"%QEMU%\qemu-system-x86_64.exe" -name "Humboldt OS" -machine q35 %HOW% -m 2048 -drive "if=pflash,format=raw,readonly=on,file=%QEMU%\share\edk2-x86_64-code.fd" -drive if=pflash,format=raw,file=firmware.vars -drive format=raw,file=humboldt.img,if=none,id=disk -device virtio-blk-pci,drive=disk -netdev user,id=net -device virtio-net-pci,netdev=net -device qemu-xhci -device usb-tablet -vga none -device VGA,xres=1440,yres=900 %MORE%
