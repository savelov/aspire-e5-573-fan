#!/bin/bash
# sudo bash install.sh            install or upgrade, load, start at every boot
# sudo bash install.sh enroll     approve the signing key (Secure Boot only;
#                                 you must be at the laptop for the next reboot)
# sudo bash install.sh remove     undo the installation
set -e
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
N=aspire-e5-573-fan M=e5573_fan
MOK=/var/lib/shim-signed/mok/MOK.der
cd "$(dirname "$(readlink -f "$0")")"
V=$(sed -n 's/^PACKAGE_VERSION="\(.*\)"$/\1/p' dkms.conf)

remove_all() {    # every installed version, so upgrades leave nothing behind
    modprobe -r $M 2>/dev/null || true
    for v in $(dkms status $N | sed -nE "s#^$N/([^,: ]+).*#\1#p" | sort -u); do
        dkms remove "$N/$v" --all
        rm -f "/usr/src/$N-$v"/{e5573_fan.c,Makefile,dkms.conf}
        rmdir "/usr/src/$N-$v" 2>/dev/null || true
    done
}

not_enrolled() {
    mokutil --sb-state 2>/dev/null | grep -q enabled &&
    mokutil --test-key "$MOK" 2>/dev/null | grep -q 'is not enrolled'
}

case "$1" in
""|enroll|remove) ;;
*) echo "usage: sudo bash install.sh [enroll|remove]"; exit 1 ;;
esac

if [ "$1" = enroll ]; then
    [ -f "$MOK" ] || { echo "no signing key yet: run 'sudo bash install.sh' first"; exit 1; }
    not_enrolled || { echo "nothing to approve"; exit; }
    echo "Choose a one-time password (8+ letters or digits)."
    mokutil --import "$MOK"
    echo
    echo "Reboot while sitting at the laptop. In the blue 'MOK management' screen:"
    echo "  Enroll MOK > Continue > Yes > your password > Reboot"
    echo "The driver then loads by itself. Check it with: sensors 'e5573_fan-*'"
    exit
fi

command -v dkms >/dev/null || { echo "dkms is missing: sudo apt install dkms"; exit 1; }
remove_all
if [ "$1" = remove ]; then echo "removed"; exit; fi
install -d "/usr/src/$N-$V"
install -m644 e5573_fan.c Makefile dkms.conf "/usr/src/$N-$V/"
dkms add "$N/$V"
dkms install "$N/$V"        # later kernels are built automatically

if not_enrolled; then
    echo
    echo "Installed, but Secure Boot blocks it until this PC's signing key is approved."
    echo "When you are at the laptop, run: sudo bash install.sh enroll"
    exit
fi

if ! modprobe $M; then
    dmesg | grep $M | tail -5
    exit 1
fi
sensors 'e5573_fan-*'
