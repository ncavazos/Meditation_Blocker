import asyncio
from bleak import BleakScanner, BleakClient

# The standard, universal Bluetooth UUID for the Heart Rate Measurement service
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_CHAR_UUID    = "00002a37-0000-1000-8000-00805f9b34fb"

def heart_rate_callback(sender, data):
    """
    Parses the standard binary BLE heart rate data packet.
    """
    flags = data[0]
    is_16_bit = flags & 1

    if is_16_bit:
        bpm = int.from_bytes(data[1:3], byteorder='little')
    else:
        bpm = data[1]

    print(f"[LIVE DATA] Your current heart rate is: {bpm} BPM")

async def main():
    print("[*] Searching for any active heart rate monitor...")
    print("    (Make sure your H808S is on your damp chest so it's awake!)")

    # Scan specifically for devices broadcasting the Heart Rate service
    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: HEART_RATE_SERVICE_UUID in ad.service_uuids
    )

    if not device:
        print("\n[-] Could not find your H808S.")
        print("    1. Is it snapped into the strap properly?")
        print("    2. Did it double-beep when you put it on?")
        print("    3. Is your phone's Bluetooth fully turned OFF?")
        return

    print(f"\n[+] Found device: {device.name or 'Unknown'} [{device.address}]")
    print("[+] Connecting to hardware data stream...")

    async with BleakClient(device.address) as client:
        if client.is_connected:
            print("[+] Connected successfully! Sit back and look at your pulse below.\n")

            # Subscribe to the live heart rate notifications
            await client.start_notify(HEART_RATE_CHAR_UUID, heart_rate_callback)

            # Keep the terminal window open to print the streaming data
            while True:
                await asyncio.sleep(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[*] Script stopped by user. Disconnecting.")
