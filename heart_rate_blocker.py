import asyncio
import subprocess
import os
from bleak import BleakScanner, BleakClient

# --- CONFIGURATION ---
BLOCK_NAME = "NonEssential"   # Match your Cold Turkey block list name exactly
MEDITATION_TARGET_BPM = 65    # The heart rate you must drop BELOW to unlock the internet
SUSTAINED_SECONDS = 10        # How many seconds you must stay calm before it unlocks
# ---------------------

HEART_RATE_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"
CT_PATH = r"C:\Program Files\Cold Turkey\Cold Turkey.exe"

# Global state tracking
calm_duration = 0
is_currently_blocked = None

def toggle_cold_turkey(action):
    """Calls Cold Turkey to either -start or -stop the block."""
    if not os.path.exists(CT_PATH):
        print("[-] Cold Turkey executable not found.")
        return

    if action == "start":
        cmd = [CT_PATH, "-start", BLOCK_NAME]
        print(f"[!] Stress detected or active state. Activating '{BLOCK_NAME}' block...")
    elif action == "stop":
        cmd = [CT_PATH, "-stop", BLOCK_NAME]
        print(f"[✓] Meditative state achieved. Deactivating '{BLOCK_NAME}' block. Enjoy!")

    subprocess.run(cmd, shell=True)

def heart_rate_callback(sender, data):
    global calm_duration, is_currently_blocked

    # Parse BLE data packet
    flags = data[0]
    is_16_bit = flags & 1
    bpm = int.from_bytes(data[1:3], byteorder='little') if is_16_bit else data[1]

    print(f"[BPM: {bpm}] Target: <{MEDITATION_TARGET_BPM} | Calm Streak: {calm_duration}/{SUSTAINED_SECONDS}s")

    # Check if you are successfully meditating
    if bpm <= MEDITATION_TARGET_BPM:
        calm_duration += 1  # Standard BLE data pushes roughly every 1 second

        # If you have been calm long enough, and you are currently blocked, UNBLOCK.
        if calm_duration >= SUSTAINED_SECONDS and is_currently_blocked != False:
            toggle_cold_turkey("stop")
            is_currently_blocked = False
    else:
        # The moment your heart rate spikes above target, reset streak and LOCK down
        calm_duration = 0
        if is_currently_blocked != True:
            toggle_cold_turkey("start")
            is_currently_blocked = True

async def main():
    print("[*] Scanning for Coospo H808S...")
    devices = await BleakScanner.discover()
    hr_device = next((d for d in devices if d.name and ("H808S" in d.name or "Coospo" in d.name)), None)

    if not hr_device:
        print("[-] H808S not found. Strap it on your chest to wake it up!")
        return

    print(f"[+] Found {hr_device.name}. Connecting...")
    async with BleakClient(hr_device.address) as client:
        if client.is_connected:
            print("[+] Connected! Start your meditation to unlock your computer.")

            # Immediately lock down on launch until meditation condition is met
            global is_currently_blocked
            toggle_cold_turkey("start")
            is_currently_blocked = True

            await client.start_notify(HEART_RATE_MEASUREMENT_UUID, heart_rate_callback)
            while True:
                await asyncio.sleep(1)

if __name__ == "__main__":
    asyncio.run(main())
