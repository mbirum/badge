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
_IRQ_CENTRAL_CONNECT = const(1)
_IRQ_CENTRAL_DISCONNECT = const(2)
_IRQ_GATTS_WRITE = const(3)
_IRQ_GATTS_READ_REQUEST = const(4)
_IRQ_SCAN_RESULT = const(5)
_IRQ_SCAN_DONE = const(6)
_IRQ_PERIPHERAL_CONNECT = const(7)
_IRQ_PERIPHERAL_DISCONNECT = const(8)
_IRQ_GATTC_SERVICE_RESULT = const(9)
_IRQ_GATTC_SERVICE_DONE = const(10)
_IRQ_GATTC_CHARACTERISTIC_RESULT = const(11)
_IRQ_GATTC_CHARACTERISTIC_DONE = const(12)
_IRQ_GATTC_DESCRIPTOR_RESULT = const(13)
_IRQ_GATTC_DESCRIPTOR_DONE = const(14)
_IRQ_GATTC_READ_RESULT = const(15)
_IRQ_GATTC_READ_DONE = const(16)
_IRQ_GATTC_WRITE_DONE = const(17)
_IRQ_GATTC_NOTIFY = const(18)
_IRQ_GATTC_INDICATE = const(19)

TARGET_NAME = "raspirecv"
SCAN_TIMEOUT_MS = 1000
MESSAGE = b"Hello from Tufty!"

small_font = PixelFont.load("/system/assets/fonts/ark.ppf")
large_font = PixelFont.load("/system/assets/fonts/absolute.ppf")

send_blue = False
my_number = 1
last_update = 0
update_interval = 5000  # milliseconds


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


def blue():
    ble = bluetooth.BLE()
    ble.active(True)

    found = {"addr": None, "addr_type": None}
    state = {"scanning": False, "conn_handle": None}
    svc_handles = []
    rx_char_handle = None

    def _irq(event, data):
        nonlocal found, state, svc_handles, rx_char_handle
        if event == _IRQ_SCAN_RESULT:
            addr_type, addr, adv_type, rssi, adv_data = data
            name = _decode_name(adv_data)
            if name == TARGET_NAME:
                found["addr"] = bytes(addr)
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
            svc_handles.append((start_handle, end_handle, uuid))
        elif event == _IRQ_GATTC_SERVICE_DONE:
            pass
        elif event == _IRQ_GATTC_CHARACTERISTIC_RESULT:
            conn_handle, def_handle, value_handle, properties, uuid = data
            if uuid == _NUS_RX_CHAR_UUID:
                rx_char_handle = value_handle
        elif event == _IRQ_GATTC_CHARACTERISTIC_DONE:
            pass
        elif event == _IRQ_GATTC_WRITE_DONE:
            pass

    ble.irq(_irq)

    # Connect
    target_addr_str = "B8:27:EB:0C:3F:CE"
    target_addr_bytes = bytes(bytes.fromhex(target_addr_str.replace(':', '')))
    addr_type = 0
    ble.gap_connect(addr_type, target_addr_bytes)

    t0 = None
    conn = None

    t0 = time.ticks_ms()
    while state["conn_handle"] is None:
        if (time.ticks_ms() - t0) > 10000:
            break
        time.sleep_ms(50)
    if state["conn_handle"] is None:
        raise RuntimeError("Failed to connect to {}".format(TARGET_NAME))   
    conn = state["conn_handle"]

    # Discover services (look for NUS)
    svc_handles = []
    ble.gattc_discover_services(conn)
    t0 = time.ticks_ms()
    while not svc_handles:
        if (time.ticks_ms() - t0) > 3000:
            break
        time.sleep_ms(50)

    
    # If service list found, check if NUS service present; if not, still attempt discovery of characteristics
    # nus_found = any(uuid == _NUS_SERVICE_UUID for (_, _, uuid) in svc_handles)

    rx_char_handle = None
    ble.gattc_discover_characteristics(conn, 1, 0xffff)
    t0 = time.ticks_ms()
    # wait for characteristic discovery or timeout
    while rx_char_handle is None:
        if (time.ticks_ms() - t0) > 3000:
            break
        time.sleep_ms(50)

    if rx_char_handle is None:
        raise RuntimeError("NUS RX characteristic not found on {}".format(TARGET_NAME))

    # Write message
    ble.gattc_write(conn, rx_char_handle, MESSAGE, 1) 
    time.sleep_ms(200)

    try:
        ble.gap_disconnect(conn)
    except Exception:
        pass



def update():
    global connected, force_update, last_update, my_number, send_blue

    if io.ticks - last_update > update_interval:
        last_update = io.ticks

        my_number = my_number + 1

        screen.brush = brushes.color(0, 0, 0)
        screen.draw(shapes.rectangle(0, 0, 160, 120))

        screen.brush = brushes.color(235, 245, 255)
        screen.text(str(my_number), 5, 5)
        
        if not send_blue:
            send_blue = True
            blue()

        force_update = False



if __name__ == "__main__":
    run(update)

