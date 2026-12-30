#!/usr/bin/env python3
"""Read-only recording of the Acer Aspire E5-573 embedded controller, to find
the fan speed and charger power registers.

Saves the ACPI tables DSDT/SSDT* and one row per second of all 256 controller
registers, battery, temperatures and CPU power, through these phases:
  idle, full CPU load, cool-down, full load again, cool-down.
The charger is left as it is; its state is recorded in the "ac" column.

  sudo python3 -I tools/ec_scan.py

Uses the kernel's ec_sys module, whose write support is off by default, and
opens the controller read-only. No register is written.
"""
import glob, multiprocessing as mp, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data")
TEST = os.environ.get("EC_TEST")                # test: a plain 256-byte file
EC = TEST or "/sys/kernel/debug/ec/ec0/io"
S = 0.03 if TEST else 1
MAXTEMP = 95
UID, GID = int(os.environ.get("SUDO_UID", os.getuid())), int(os.environ.get("SUDO_GID", os.getgid()))


def rd(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def hwmon(name, leaf):
    for d in glob.glob("/sys/class/hwmon/hwmon*"):
        if rd(d + "/name") == name:
            return d + "/" + leaf
    return ""


def burn():
    while True:
        pass


def main():
    if not TEST and os.geteuid():
        sys.exit("run with sudo")
    os.makedirs(OUT, exist_ok=True)
    os.chown(OUT, UID, GID)

    if not TEST:
        for t in ["DSDT"] + [os.path.basename(p) for p in glob.glob("/sys/firmware/acpi/tables/SSDT*")]:
            dst = os.path.join(OUT, t + ".dat")
            shutil.copyfile("/sys/firmware/acpi/tables/" + t, dst)
            os.chown(dst, UID, GID)
        print("ACPI tables saved")

    loaded = False
    if not TEST and not os.path.exists("/sys/module/ec_sys"):
        subprocess.run(["modprobe", "ec_sys"], check=True)
        loaded = True
    ws = rd("/sys/module/ec_sys/parameters/write_support")
    if ws not in ("", "N"):
        sys.exit("ec_sys was loaded with write support; run 'sudo modprobe -r ec_sys' first")

    bat, ac = "/sys/class/power_supply/BAT1/", "/sys/class/power_supply/ACAD/online"
    cpu, acpi = hwmon("coretemp", "temp1_input"), hwmon("acpitz", "temp1_input")
    rapl = "/sys/class/powercap/intel-rapl:0/energy_uj"
    cols = ["ac", "status", "bat_mV", "bat_mA", "bat_mAh", "cpu_mC", "acpi_mC", "pkg_uJ"]
    procs = []

    def sample():
        fd = os.open(EC, os.O_RDONLY)
        try:
            b = b""
            while len(b) < 256:
                x = os.read(fd, 256 - len(b))
                if not x:
                    break
                b += x
        finally:
            os.close(fd)
        if len(b) != 256:
            sys.exit("controller read returned %d bytes" % len(b))
        k = lambda n: str(int(rd(bat + n, "0") or 0) // 1000)
        return [rd(ac), rd(bat + "status"), k("voltage_now"), k("current_now"), k("charge_now"),
                rd(cpu), rd(acpi), rd(rapl)] + [str(v) for v in b]

    def stop():
        for p in procs:
            p.terminate()
        procs.clear()

    path = os.path.join(OUT, "ec_scan.csv")
    try:
        if len(set(sample()[len(cols):])) == 1:
            sys.exit("the controller returns nothing useful, stopping")
        with open(path, "w") as f:
            os.fchown(f.fileno(), UID, GID)
            f.write("t,phase," + ",".join(cols) + "," + ",".join("%02x" % i for i in range(256)) + "\n")
            t0 = time.time()

            def phase(name, secs, load=False):
                print("%s: %d s" % (name, secs), flush=True)
                stop()
                if load:
                    procs.extend(mp.Process(target=burn, daemon=True) for _ in range(os.cpu_count()))
                    for p in procs:
                        p.start()
                end = time.time() + secs * S
                while time.time() < end:
                    row = sample()
                    f.write("%.1f,%s," % (time.time() - t0, name) + ",".join(row) + "\n")
                    f.flush()
                    if load and row[5] and int(row[5]) >= MAXTEMP * 1000:
                        print("  %d C reached, ending the load early" % MAXTEMP)
                        break
                    time.sleep(S)
                stop()

            phase("idle", 45)
            phase("load1", 90, True)
            phase("cool1", 90)
            phase("load2", 60, True)
            phase("cool2", 75)
        print("Done:", path)
    except KeyboardInterrupt:
        print("\nstopped; partial data is in", path)
    finally:
        stop()
        if loaded:
            subprocess.run(["modprobe", "-r", "ec_sys"])


if __name__ == "__main__":
    main()
