import time
import bluetooth
import badgeware

# /Volumes/BADGER/apps/bluetooth/app.py
# Tufty Badger 2350 BLE client example that looks for a device named "raspirecv"
# and sends a simple message over the Nordic UART Service (NUS) RX characteristic.
# Uses badgeware.run to start the app and displays errors on the badge screen.


# Nordic UART Service (NUS) UUIDs (common BLE UART profile)
_NUS_SERVICE_UUID = bluetooth.UUID("6e400001-b5a3-f393-e0a9-e50e24dcca9e")
_NUS_RX_CHAR_UUID = bluetooth.UUID("6e400002-b5a3-f393-e0a9-e50e24dcca9e")  # write here

# BLE IRQ event codes (MicroPython ubluetooth)
_IRQ_SCAN_RESULT = 5
_IRQ_SCAN_DONE = 6
_IRQ_PERIPHERAL_CONNECT = 7
_IRQ_PERIPHERAL_DISCONNECT = 8
_IRQ_GATTC_SERVICE_RESULT = 9
_IRQ_GATTC_SERVICE_DONE = 10
_IRQ_GATTC_CHARACTERISTIC_RESULT = 11
_IRQ_GATTC_CHARACTERISTIC_DONE = 12
_IRQ_GATTC_WRITE_DONE = 17

TARGET_NAME = "raspirecv"
SCAN_TIMEOUT_MS = 8000
MESSAGE = b"Hello from Tufty!"

# helper to decode a "Complete Local Name" (type 0x09) from adv data
def _decode_name(adv):
    i = 0
    try:
        while i + 1 < len(adv):
            length = adv[i]
            if length == 0:
                break
            ad_type = adv[i + 1]
            if ad_type == 0x09:
                start = i + 2
                end = start + length - 1
                return adv[start:end].decode("utf-8", "ignore")
            i += 1 + length
    except Exception:
        pass
    return None

def _show_error_on_screen(err):
    s = getattr(badgeware, "screen", None)
    try:
        if s is None:
            raise Exception
        # try several common screen APIs gracefully
        try:
            s.clear()
            s.text(0, 0, str(err))
            s.show()
            return
        except Exception:
            pass
        try:
            s.fill(0)
            s.text(str(err), 0, 0)
            s.update()
            return
        except Exception:
            pass
        try:
            s.draw_text(0, 0, str(err))
            s.refresh()
            return
        except Exception:
            pass
    except Exception:
        pass
    # fallback to console
    print("ERROR:", err)

def app():
    ble = bluetooth.BLE()
    ble.active(True)

    found = {"addr": None, "addr_type": None}
    state = {"scanning": False, "conn_handle": None}
    svc_handles = []
    rx_char_handle = None

    def irq(event, data):
        nonlocal found, state, svc_handles, rx_char_handle
        if event == _IRQ_SCAN_RESULT:
            addr_type, addr, adv_type, rssi, adv_data = data
            name = _decode_name(adv_data)
            if name == TARGET_NAME:
                found["addr"] = bytes(addr)  # copy of address bytes
                found["addr_type"] = addr_type
        elif event == _IRQ_SCAN_DONE:
            state["scanning"] = False
        elif event == _IRQ_PERIPHERAL_CONNECT:
            conn_handle, addr_type, addr = data
            state["conn_handle"] = conn_handle
        elif event == _IRQ_PERIPHERAL_DISCONNECT:
            conn_handle, addr_type, addr = data
            state["conn_handle"] = None
        elif event == _IRQ_GATTC_SERVICE_RESULT:
            conn_handle, start_handle, end_handle, uuid = data
            # record service handles for later characteristic discovery
            svc_handles.append((start_handle, end_handle, uuid))
        elif event == _IRQ_GATTC_SERVICE_DONE:
            # service discovery finished
            pass
        elif event == _IRQ_GATTC_CHARACTERISTIC_RESULT:
            conn_handle, def_handle, value_handle, properties, uuid = data
            # found a characteristic; check if it's the NUS RX characteristic
            if uuid == _NUS_RX_CHAR_UUID:
                rx_char_handle = value_handle
        elif event == _IRQ_GATTC_CHARACTERISTIC_DONE:
            pass
        elif event == _IRQ_GATTC_WRITE_DONE:
            # write completed
            pass

    ble.irq(irq)

    try:
        # 1) Scan for the target device
        state["scanning"] = True
        ble.gap_scan(SCAN_TIMEOUT_MS, 30000, 30000)
        start = time.ticks_ms()
        while state["scanning"] and found["addr"] is None:
            if time.ticks_diff(time.ticks_ms(), start) > SCAN_TIMEOUT_MS + 500:
                break
            time.sleep_ms(50)

        if found["addr"] is None:
            raise RuntimeError("Device '{}' not found".format(TARGET_NAME))

        # 2) Connect
        ble.gap_connect(found["addr_type"], found["addr"])

        # wait for connection
        t0 = time.ticks_ms()
        while state["conn_handle"] is None and time.ticks_diff(time.ticks_ms(), t0) < 5000:
            time.sleep_ms(50)
        if state["conn_handle"] is None:
            raise RuntimeError("Failed to connect to {}".format(TARGET_NAME))
        conn = state["conn_handle"]

        # 3) Discover services (look for NUS)
        svc_handles = []
        ble.gattc_discover_services(conn)
        t0 = time.ticks_ms()
        while not svc_handles and time.ticks_diff(time.ticks_ms(), t0) < 3000:
            time.sleep_ms(50)

        # If service list found, check if NUS service present; if not, still attempt discovery of characteristics
        nus_found = any(uuid == _NUS_SERVICE_UUID for (_, _, uuid) in svc_handles)
        # Discover characteristics for the whole peer (start at 1)
        rx_char_handle = None
        ble.gattc_discover_characteristics(conn, 1, 0xFFFF)
        t0 = time.ticks_ms()
        # wait for characteristic discovery or timeout
        while rx_char_handle is None and time.ticks_diff(time.ticks_ms(), t0) < 3000:
            time.sleep_ms(50)

        if rx_char_handle is None:
            # If we didn't find the NUS RX char, try a best-effort: attempt to write to handle 0x0025 etc is risky.
            raise RuntimeError("NUS RX characteristic not found on {}".format(TARGET_NAME))

        # 4) Write message
        ble.gattc_write(conn, rx_char_handle, MESSAGE, 1)  # 1 = write with response (or without depending impl)
        # Optionally wait a moment for write completion
        time.sleep_ms(200)

        # success message on badge screen if available
        try:
            s = badgeware.screen
            try:
                s.clear()
                s.text(0, 0, "Sent: {}".format(MESSAGE.decode()))
                s.show()
            except Exception:
                # fallback print
                print("Sent:", MESSAGE)
        except Exception:
            print("Sent:", MESSAGE)

        # disconnect cleanly
        try:
            ble.gap_disconnect(conn)
        except Exception:
            pass

    except Exception as e:
        _show_error_on_screen(e)

# start the app using badgeware.run as requested
badgeware.run(app)