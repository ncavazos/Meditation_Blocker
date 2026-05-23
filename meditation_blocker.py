import asyncio
import os
import subprocess
import time
from collections import deque
from bleak import BleakScanner, BleakClient

# --- YOUR CUSTOM CONFIGURATION ---
BLOCK_NAME = "NonEssential"
MEDITATION_TARGET_BPM = 52
BUFFER_SIZE_SECONDS = 60

BROWSERS_TO_CLOSE = ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"]
# ---------------------------------

HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_CHAR_UUID    = "00002a37-0000-1000-8000-00805f9b34fb"
CT_PATH = r"C:\Program Files\Cold Turkey\Cold Turkey Blocker.exe"

hr_window = deque(maxlen=BUFFER_SIZE_SECONDS)
is_currently_blocked = None
last_packet_time = 0  # Monitors the physical timing of incoming data

def toggle_blocker(action):
    global is_currently_blocked
    if os.path.exists(CT_PATH):
        cmd = f'"{CT_PATH}" -{action} "{BLOCK_NAME}"'
        subprocess.run(cmd, shell=True, capture_output=True)

    if action == "start":
        print(f"\n[!] Biometric Firewall Engaged: Locking {BLOCK_NAME} & terminating browsers...")
        for browser in BROWSERS_TO_CLOSE:
            subprocess.run(f"taskkill /f /im {browser}", shell=True, capture_output=True)
        is_currently_blocked = True
    elif action == "stop":
        print("\n[✓] Zen sustained: Moving average verified. Browsers released!")
        is_currently_blocked = False

def heart_rate_callback(sender, data):
    global is_currently_blocked, last_packet_time

    # Mark the precise timestamp of this received pulse packet
    last_packet_time = time.time()

    flags = data[0]
    is_16_bit = flags & 1
    bpm = int.from_bytes(data[1:3], byteorder='little') if is_16_bit else data[1]

    # --- SHIELD 1: BIOLOGICAL SANITY CHECK (ANTI-FLATLINE TRAP) ---
    if bpm < 40 or bpm > 200:
        print(f"[!] SYSTEM EXPLOIT DETECTED (BPM: {bpm}) | Sensor removed? Maintaining Lockout... ", end="\r")
        # Flush the buffer completely so a sequence of zeros cannot linger
        hr_window.clear()
        if is_currently_blocked != True:
            toggle_blocker("start")
        return

    hr_window.append(bpm)
    rolling_average = sum(hr_window) / len(hr_window)

    print(f"[Instant BPM: {bpm}] | [1-Min Average: {rolling_average:.1f}] | Buffer: {len(hr_window)}/{BUFFER_SIZE_SECONDS}s", end="\r")

    if len(hr_window) < 5:
        return

    if rolling_average <= MEDITATION_TARGET_BPM:
        if is_currently_blocked != False:
            toggle_blocker("stop")
    else:
        if is_currently_blocked != True:
            toggle_blocker("start")

async def monitor_silence():
    """--- SHIELD 2: THE WATCHDOG TIMER ---
    Runs in the background. If the device stops transmitting packets completely,
    it locks down the operating system within 3 seconds."""
    global is_currently_blocked, last_packet_time
    while True:
        await asyncio.sleep(1)
        # If the script is actively running but hasn't seen a heartbeat packet in 3 seconds
        if last_packet_time != 0 and (time.time() - last_packet_time > 3):
            if is_currently_blocked != True:
                print("\n[!] DATA STREAM DISCONNECTED | Did you remove the tracker? Engaging Emergency Lockout...")
                hr_window.clear()
                toggle_blocker("start")

async def main():
    global last_packet_time
    print("[*] Locating your biometric hardware target...")
    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: HEART_RATE_SERVICE_UUID in ad.service_uuids
    )

    if not device:
        print("[-] Target sensor offline.")
        return

    print(f"[+] Found hardware channel. Syncing stream...")
    async with BleakClient(device.address) as client:
        if client.is_connected:
            print("[+] Channel Open. Injecting default block arrays...")
            toggle_blocker("start")
            last_packet_time = time.time()

            # Subscribe to the Bluetooth notification updates
            await client.start_notify(HEART_RATE_CHAR_UUID, heart_rate_callback)

            # Run the data timeout watchdog concurrently alongside the main loop
            await monitor_silence()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Engine suspended. Cleanup instructions deployed.")
