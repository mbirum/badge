import sys
import os
import time
from badgeware import io, brushes, shapes, Image, run, PixelFont, screen, Matrix, file_exists
from common import get_screen_char_limit, wrap_print
from aye_arr.nec import NECSender
from pimoroni import RGBLED

sys.path.insert(0, "/system/apps/IR")
os.chdir("/system/apps/IR")

tick = 1
last_tick = 0
update_interval_ms = 10
screen.font = PixelFont.load("/system/assets/fonts/ark.ppf")
screen_text = ""
errored = False

# Pin configuration
IR_TX_PIN = 0
LED_PINS = (18, 19, 20)

sender = NECSender(IR_TX_PIN, 0, 0)  # pin, PIO, state machine
led = RGBLED(*LED_PINS)


def init():
    global sender, errored, screen_text
    try:
        sender.start()
        screen_text = "initialized"
    except Exception as e:
        errored = True
        screen_text = str(e)


def update():
    global sender, tick, last_tick, errored, screen_text

    if io.ticks - last_tick > update_interval_ms:
        last_tick = io.ticks
        tick = tick + 1

        if not errored:
            # Send IR
            if io.BUTTON_UP in io.held:
                screen_text = f'up'
                sender.send_addr_cmd(0x45, 0x66)
            elif io.BUTTON_DOWN in io.held:
                screen_text = f'down'
                sender.send_addr_cmd(0x45, 0x67)
            elif io.BUTTON_A in io.held:
                screen_text = f'left'
                sender.send_addr_cmd(0x45, 0x68)
            elif io.BUTTON_C in io.held:
                screen_text = f'right'
                sender.send_addr_cmd(0x45, 0x69)
            
        elif not screen_text.startswith("error - "):
            screen_text = f'error - {screen_text}'

        # Draw
        screen.brush = brushes.color(0, 0, 0)
        screen.draw(shapes.rectangle(0, 0, 160, 120))

        screen.brush = brushes.color(235, 245, 255)
        screen.text(str(tick), 2, 2)
        wrap_print(screen_text, 2, 15)
    

def on_exit():
    global sender
    sender.stop()


if __name__ == "__main__":
    run(update)

