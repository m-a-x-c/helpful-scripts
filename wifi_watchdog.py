"""
wifi_watchdog.py

Keeps monerod.exe running overnight and auto-reconnects to Superloop_WiFi
if the connection drops, then restarts monerod once the connection is back.

Must be run as Administrator.
"""

import ctypes
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime

# --- Constants ---
TARGET_SSID    = "Superloop_WiFi"
WIFI_INTERFACE = "Wi-Fi"
MONEROD_CMD    = [
    r"C:\Program Files\Monero GUI Wallet\monerod.exe",
    "--data-dir", r"E:\Monero Blockchain",
]
CHECK_INTERVAL    = 5   # seconds between WiFi/internet checks
RECONNECT_TIMEOUT = 60  # max seconds to wait per reconnect attempt


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def get_current_ssid():
    """Return the currently connected SSID, or None."""
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True, text=True, timeout=10
        )
        for line in result.stdout.splitlines():
            key, _, val = line.strip().partition(":")
            if key.strip() == "SSID":
                return val.strip()
    except Exception:
        pass
    return None


def check_internet():
    """Return True if 8.8.8.8:53 is reachable."""
    try:
        with socket.create_connection(("8.8.8.8", 53), timeout=3):
            return True
    except OSError:
        return False


def reconnect_wifi():
    """Disconnect and reconnect to TARGET_SSID. Returns True if successful."""
    log("Disconnecting from WiFi...")
    subprocess.run(
        ["netsh", "wlan", "disconnect", f"interface={WIFI_INTERFACE}"],
        capture_output=True, timeout=10
    )
    time.sleep(2)

    log(f"Connecting to {TARGET_SSID}...")
    subprocess.run(
        ["netsh", "wlan", "connect", f"name={TARGET_SSID}", f"interface={WIFI_INTERFACE}"],
        capture_output=True, timeout=10
    )

    deadline = time.time() + RECONNECT_TIMEOUT
    while time.time() < deadline:
        time.sleep(3)
        ssid = get_current_ssid()
        ssid_ok = ssid == TARGET_SSID
        internet_ok = check_internet()
        if ssid_ok and internet_ok:
            return True
        if not ssid_ok:
            log(f"  Waiting for SSID... (current: {ssid!r})")
        else:
            log("  SSID ok, waiting for internet...")

    return False


def monerod_thread_fn(stop_event: threading.Event, run_event: threading.Event,
                      proc_holder: list):
    """
    Launches monerod whenever run_event is set, and keeps it running.
    Waits (paused) when run_event is cleared by the watchdog during reconnect.

    proc_holder is a one-element list used to share the Popen handle with the
    watchdog so it can terminate the process before clearing run_event.
    """
    while not stop_event.is_set():
        # Wait until watchdog says it's ok to run
        run_event.wait()
        if stop_event.is_set():
            break

        log("Launching monerod...")
        try:
            p = subprocess.Popen(MONEROD_CMD)
        except FileNotFoundError:
            log(f"ERROR: monerod not found at {MONEROD_CMD[0]}")
            stop_event.set()
            break

        proc_holder[0] = p
        log(f"monerod started (pid {p.pid})")

        # Wait for process to exit, checking stop/run events
        while not stop_event.is_set():
            try:
                p.wait(timeout=1)
                break  # process exited
            except subprocess.TimeoutExpired:
                # If watchdog paused us, stop waiting on this process
                if not run_event.is_set():
                    break

        proc_holder[0] = None

        if stop_event.is_set():
            break

        if not run_event.is_set():
            # Watchdog killed monerod and cleared run_event — wait for it to
            # reconnect and set run_event again before we relaunch
            log("monerod paused, waiting for WiFi reconnect...")
            continue

        # monerod exited on its own (crash/normal exit) — restart after delay
        log("monerod exited unexpectedly. Restarting in 5s...")
        time.sleep(5)


def watchdog_loop(stop_event: threading.Event, run_event: threading.Event,
                  proc_holder: list):
    """Checks WiFi + internet every CHECK_INTERVAL seconds."""
    while not stop_event.is_set():
        time.sleep(CHECK_INTERVAL)
        if stop_event.is_set():
            break

        ssid = get_current_ssid()
        ssid_ok = ssid == TARGET_SSID
        internet_ok = check_internet()

        if ssid_ok and internet_ok:
            continue

        # Connection lost
        if not ssid_ok:
            log(f"WiFi check FAILED: SSID is {ssid!r} (expected {TARGET_SSID!r})")
        if not internet_ok:
            log("Internet check FAILED: cannot reach 8.8.8.8:53")

        # 1. Pause the monerod thread: clear run_event first so it won't relaunch,
        #    then terminate any running process.
        run_event.clear()
        p = proc_holder[0]
        if p and p.poll() is None:
            log(f"Killing monerod (pid {p.pid})...")
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
            log("monerod stopped.")
        proc_holder[0] = None

        # 2. Reconnect — retry indefinitely until success or Ctrl+C
        attempt = 0
        reconnected = False
        while not stop_event.is_set() and not reconnected:
            attempt += 1
            log(f"Reconnect attempt {attempt}...")
            reconnected = reconnect_wifi()
            if reconnected:
                log(f"Reconnected to {TARGET_SSID} successfully.")
            else:
                log(f"Reconnect attempt {attempt} timed out. Retrying in 10s...")
                time.sleep(10)

        if stop_event.is_set():
            break

        # 3. Resume monerod
        log("Resuming monerod...")
        run_event.set()


def main():
    if not ctypes.windll.shell32.IsUserAnAdmin():
        print("ERROR: This script must be run as Administrator.")
        print("Right-click your terminal and choose 'Run as administrator'.")
        sys.exit(1)

    current_ssid = get_current_ssid()
    internet_ok = check_internet()
    ssid_ok = current_ssid == TARGET_SSID

    log("Starting wifi_watchdog.py")
    log(f"Current SSID  : {current_ssid!r} ({'OK' if ssid_ok else 'MISMATCH'})")
    log(f"Internet      : {'OK' if internet_ok else 'NO CONNECTION'}")
    log(f"monerod       : {MONEROD_CMD[0]}")
    log(f"Check interval: {CHECK_INTERVAL}s | Reconnect timeout: {RECONNECT_TIMEOUT}s/attempt")
    log("-" * 60)

    stop_event = threading.Event()
    run_event  = threading.Event()
    run_event.set()          # allow monerod to start immediately
    proc_holder = [None]     # proc_holder[0] = current Popen or None

    mthread = threading.Thread(
        target=monerod_thread_fn,
        args=(stop_event, run_event, proc_holder),
        daemon=True,
        name="monerod",
    )
    mthread.start()

    try:
        watchdog_loop(stop_event, run_event, proc_holder)
    except KeyboardInterrupt:
        log("Ctrl+C received. Shutting down...")
    finally:
        stop_event.set()
        run_event.set()  # unblock monerod thread if it's waiting
        # Kill any running monerod process
        p = proc_holder[0]
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        mthread.join(timeout=5)
        log("Goodbye.")


if __name__ == "__main__":
    main()
