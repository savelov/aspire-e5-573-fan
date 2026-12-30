# aspire-e5-573-fan

Linux fan speed sensor for the **Acer Aspire E5-573** (board ZORO_BH). A small
read-only hwmon driver, modelled on
[tm1701-fan](https://github.com/savelov/tm1701-fan) and
[ideapad-s540-fan](https://github.com/savelov/ideapad-s540-fan).

**Status: the driver compiles but has not been loaded yet.** The register was
found in a recording from one laptop and has not been checked against a
tachometer.

## Without installing anything

    sudo python3 -I tools/fanspeed.py

shows the fan speed and CPU temperature live. It uses the kernel's own signed
`ec_sys` module, so it should work with Secure Boot on.

## Install the driver

    sudo apt install dkms lm-sensors
    sudo bash install.sh           # build, sign, load at every boot
    sudo bash install.sh enroll    # Secure Boot only: approve the signing key
    sudo bash install.sh remove    # undo

With Secure Boot on, the driver stays blocked until the key is approved. That
happens in a blue screen during the next reboot, so **be at the laptop** for it;
it cannot be done over a remote connection.

`remove` leaves an approved signing key in place, as other drivers may use it.

## How it works

The laptop has a standard ACPI embedded controller, read with the kernel's
`ec_read()`.

| Offset | Meaning | Source |
|---|---|---|
| `0x5c`-`0x5d` | Fan speed, RPM, big endian | inferred |
| `0x55` | Fan level, 1-4 seen (not used) | inferred |
| `0x58` | CPU temperature, °C (not used) | DSDT (`CTMP`) |

In a recording of idle, full CPU load and cool-down, with the load repeated, the
speed followed the fan level both times:

| Level | Median speed |
|---|---|
| 1 | 2085 RPM |
| 2 | 2193 RPM |
| 3 | 2557 RPM |
| 4 | 2803 RPM |

Only one fan reading was found. No charger power reading was found either, but
the laptop was on the charger for the whole recording. The driver never writes
to the controller.

## Recorded on

BIOS V1.25, Ubuntu 26.04, kernel 7.0.0-56, Secure Boot on. The driver loads only
when the DMI data says `Acer` / `Aspire E5-573` / `ZORO_BH`. Another BIOS version
could use different offsets.

## Tools

`tools/ec_scan.py` makes the recording used to find the registers: about 6
minutes, with the CPU at full load for up to 90 seconds at a time. It saves to
`data/`, which is not included here.

License: GPL-2.0
