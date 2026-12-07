# Pretends to be reacTIVision, so you can test without the phone or printed markers.
# Type letters with an optional angle in degrees, for example:
#     CAT              puts C, A and T on the table (angle 0)
#     C@30 A@150 T@270 puts the letters on the table turned by 30, 150 and 270 degrees
# Press Enter on an empty line to clear the table. Type q to quit.
#   python fake_tuio.py

import math
import threading
import time

from pythonosc.osc_bundle_builder import OscBundleBuilder, IMMEDIATELY
from pythonosc.osc_message_builder import OscMessageBuilder
from pythonosc.udp_client import UDPClient

import config

markers = []        # list of (letter, angle in degrees)
running = True


def make_message(*args):
    builder = OscMessageBuilder(address="/tuio/2Dobj")
    for arg in args:
        builder.add_arg(arg)
    return builder.build()


def parse(text):
    result = []
    for token in text.upper().split():
        if "@" in token:
            letter, angle = token.split("@", 1)
            try:
                result.append((letter[:1], float(angle)))
            except ValueError:
                pass
        else:
            for letter in token:
                if "A" <= letter <= "Z":
                    result.append((letter, 0.0))
    return [(l, a) for l, a in result if "A" <= l <= "Z"]


def send_loop():
    client = UDPClient("127.0.0.1", config.TUIO_PORT)
    frame = 0
    while running:
        current = list(markers)
        bundle = OscBundleBuilder(IMMEDIATELY)
        bundle.add_content(make_message("source", "fake@localhost"))
        bundle.add_content(make_message("alive", *range(len(current))))
        for i, (letter, angle) in enumerate(current):
            marker_id = ord(letter) - ord("A")
            x = (i + 1) / (len(current) + 1)               # spread letters from left to right
            bundle.add_content(make_message("set", i, marker_id, x, 0.5, math.radians(angle),
                                            0.0, 0.0, 0.0, 0.0, 0.0))
        frame += 1
        bundle.add_content(make_message("fseq", frame))
        client.send(bundle.build())
        time.sleep(1 / 30)                                 # about 30 frames per second


thread = threading.Thread(target=send_loop, daemon=True)
thread.start()
print("Fake reacTIVision started. Examples: CAT   or   C@30 A@150 T@270   (q to quit)")
while True:
    text = input("Markers on the table: ").strip()
    if text.upper() == "Q":
        break
    markers = parse(text)
running = False
