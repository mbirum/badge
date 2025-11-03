import sys
import os

sys.path.insert(0, "/system/apps/bluetooth")
os.chdir("/system/apps/bluetooth")


from badgeware import io, brushes, shapes, Image, run, PixelFont, screen, Matrix, file_exists
import random
import math
import network
from urllib.urequest import urlopen
import gc
import sys
import json
import ubluetooth as bluetooth
import time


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

_ADV_TYPE_NAME = const(0x09)

TARGET_NAME = "raspirecv"
SCAN_TIMEOUT_MS = 15000
MESSAGE = b"Hello from Tufty!"

small_font = PixelFont.load("/system/assets/fonts/ark.ppf")
large_font = PixelFont.load("/system/assets/fonts/absolute.ppf")

my_number = 1
last_update = 0
update_interval = 1000  # milliseconds

scanned = False
targets = []
target_index = 0

# helper to decode a "Complete Local Name" (type 0x09) from adv data
# def _decode_name(adv):
#     i = 0
#     try:
#         while i + 1 < len(adv):
#             length = adv[i]
#             if length == 0:
#                 break
#             ad_type = adv[i + 1]
#             if ad_type == 0x09:
#                 start = i + 2
#                 end = start + length - 1
#                 return adv[start:end].decode("utf-8", "ignore")
#             i += 1 + length
#     except Exception:
#         pass
#     return None

def _decode_field(payload, adv_type):
    i = 0
    result = []
    while i + 1 < len(payload):
        if payload[i + 1] == adv_type:
            result.append(payload[i + 2 : i + payload[i] + 1])
        i += 1 + payload[i]
    return result


def _decode_name(payload):
    n = _decode_field(payload, _ADV_TYPE_NAME)
    return str(n[0], "utf-8") if n else "n/a"


def _show_error_on_screen(err):
    with open("/system/apps/bluetooth/error.txt", "w") as file_obj:
        file_obj.write(str(err))
        
    screen.font = small_font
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


def blue():
    global targets
    # ble = None
    # try:
    ble = bluetooth.BLE()
    ble.active(True)
    # except Exception as e:
        # _show_error_on_screen(e)

    state = {"scanning": False, "conn_handle": None}
    svc_handles = []
    rx_char_handle = None

    def _irq(event, data):
        global targets
        nonlocal state, svc_handles, rx_char_handle
        if event == _IRQ_SCAN_RESULT:
            addr_type, addr, adv_type, rssi, adv_data = data
            name = _decode_name(adv_data)
            found = {
                "addr": bytes(addr),
                "addr_type": addr_type,
                "name": name
            }
            if found not in targets:
                targets.append(found)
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

    ble.irq(_irq)

    # 1) Scan for the target device
    try:
        state["scanning"] = True
        ble.gap_scan(SCAN_TIMEOUT_MS, 30000, 30000)
    except Exception as e:
        _show_error_on_screen(e)



def update():
    global last_update, my_number, scanned, targets, target_index

    if io.ticks - last_update > update_interval:
        last_update = io.ticks

        my_number = my_number + 1

        screen.brush = brushes.color(0, 0, 0)
        screen.draw(shapes.rectangle(0, 0, 160, 120))

        screen.brush = brushes.color(235, 245, 255)
        screen.text(str(my_number), 5, 5)
        screen.text(str(target_index), 30, 5)

        if not scanned:
            scanned = True
            blue()

        if len(targets) > 0:
            target = targets[target_index]
            addr = target['addr']
            addr_type = target['addr_type']
            name = target['name']

            target_addr_str = "B8:27:EB:0C:3F:CE"
            target_addr_bytes = str(bytes(bytes.fromhex(target_addr_str.replace(':', ''))))
            found_addr_str = str(addr)
            # if found_addr_str == target_addr_str:
            screen.brush = brushes.color(235, 245, 255)
            screen.text(target_addr_bytes, 5, 15)
            screen.text(str(addr), 5, 30)
            screen.text(str(addr_type), 5, 45)
            # screen.text(str(name), 5, 45)
            target_index = target_index + 1
            if target_index >= len(targets):
                target_index = 0
        



if __name__ == "__main__":
    run(update)

