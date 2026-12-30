#!/usr/bin/env python3
"""Live fan speed for the Acer Aspire E5-573, without the driver. Read-only.

  sudo python3 -I tools/fanspeed.py        (Ctrl+C stops it)

Uses the kernel's own signed ec_sys module, so it works with Secure Boot on.
"""
import glob, os, subprocess, sys, time

EC = "/sys/kernel/debug/ec/ec0/io"


def rd(path):
    with open(path) as f:
        return f.read().strip()


def fan():
    fd = os.open(EC, os.O_RDONLY)
    try:
        for _ in range(3):
            hi, lo = os.pread(fd, 2, 0x5c)
            if os.pread(fd, 1, 0x5c)[0] == hi:
                return hi << 8 | lo
    finally:
        os.close(fd)
    return None


def main():
    if rd("/sys/class/dmi/id/product_name") != "Aspire E5-573":
        sys.exit("this is not an Aspire E5-573")
    if os.geteuid():
        sys.exit("run with sudo")
    loaded = not os.path.exists("/sys/module/ec_sys")
    if loaded:
        subprocess.run(["modprobe", "ec_sys"], check=True)
    cpu = next((d + "/temp1_input" for d in glob.glob("/sys/class/hwmon/hwmon*")
                if rd(d + "/name") == "coretemp"), None)
    try:
        while True:
            rpm = fan()
            temp = "%d C" % (int(rd(cpu)) // 1000) if cpu else "?"
            print("Fan %s RPM   CPU %s" % ("?" if rpm is None else rpm, temp), flush=True)
            time.sleep(1)
    except KeyboardInterrupt:
        print()
    finally:
        if loaded:
            subprocess.run(["modprobe", "-r", "ec_sys"])


if __name__ == "__main__":
    main()
