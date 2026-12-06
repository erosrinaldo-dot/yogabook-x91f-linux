#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Userspace driver for the "Halo" touch keyboard of the Lenovo Yoga Book
YB1-X91F (Windows model) under Linux.

The Halo is the Goodix GDIX1001 touch panel ("Goodix Capacitive TouchScreen").
The kernel driver lenovo-yogabook switches it to keyboard mode and lights it
up, but it still reports absolute touches. This program grabs that device,
turns touches into key presses (virtual keyboard) and turns the area below
the space bar into a touchpad (virtual mouse), through uinput.

Layout: the SPANISH Halo (Ñ, Ç, BloqMayús). Keys are emitted as physical key
codes, so set the desktop keyboard layout to "es" to get the printed symbols.
Other Halo layouts (ISO) share the same key positions; US (ANSI) would differ
around Enter and left Shift.

Geometry was measured on one unit: from a photo of the keyboard plus recorded
touches. Sensor axes: y = left to right (0..1919), x = bottom to top (0..1199).
Each row maps "photo pixels" to sensor y with  y = offset + px * slope.
Run with --debug to print every touch (x, y -> key) and recalibrate.

Touchpad: one finger moves, short tap = left click, two fingers = scroll,
left and right strips = left and right buttons (held while touched).
F1..F12 send the printed media functions; with Fn held they send F1..F12.
"""
import sys
import time
import evdev
from evdev import ecodes as e, UInput

DEBUG = '--debug' in sys.argv

K = e
# (name, sensor x_min, sensor x_max, slope, offset, [(left_px, right_px, code), ...])
ROWS = [
    ('F', 1085, 1200, 1.378, -254, [
        (140, 268, K.KEY_ESC), (270, 359, 'F1'), (359, 446, 'F2'), (446, 531, 'F3'),
        (531, 621, 'F4'), (621, 711, 'F5'), (711, 796, 'F6'), (796, 881, 'F7'),
        (881, 971, 'F8'), (971, 1059, 'F9'), (1059, 1143, 'F10'), (1143, 1228, 'F11'),
        (1228, 1317, 'F12'), (1317, 1443, K.KEY_DELETE), (1443, 1600, K.KEY_BACKSPACE)]),
    ('NUM', 945, 1085, 1.344, -213, [
        (140, 216, K.KEY_GRAVE), (216, 325, K.KEY_1), (325, 435, K.KEY_2), (435, 545, K.KEY_3),
        (545, 652, K.KEY_4), (652, 760, K.KEY_5), (760, 867, K.KEY_6), (867, 976, K.KEY_7),
        (976, 1083, K.KEY_8), (1083, 1190, K.KEY_9), (1190, 1297, K.KEY_0),
        (1297, 1371, K.KEY_MINUS), (1371, 1446, K.KEY_EQUAL), (1446, 1600, K.KEY_BACKSPACE)]),
    ('Q', 787, 945, 1.3103, -172.6, [
        (120, 235, K.KEY_TAB), (235, 346, K.KEY_Q), (346, 457, K.KEY_W), (457, 569, K.KEY_E),
        (569, 678, K.KEY_R), (678, 787, K.KEY_T), (787, 896, K.KEY_Y), (896, 1004, K.KEY_U),
        (1004, 1113, K.KEY_I), (1113, 1222, K.KEY_O), (1222, 1330, K.KEY_P),
        (1330, 1406, K.KEY_LEFTBRACE), (1406, 1492, K.KEY_RIGHTBRACE), (1492, 1620, K.KEY_ENTER)]),
    ('A', 632, 787, 1.276, -131.6, [
        (110, 256, K.KEY_CAPSLOCK), (256, 367, K.KEY_A), (367, 480, K.KEY_S), (480, 591, K.KEY_D),
        (591, 704, K.KEY_F), (704, 813, K.KEY_G), (813, 923, K.KEY_H), (923, 1035, K.KEY_J),
        (1035, 1146, K.KEY_K), (1146, 1257, K.KEY_L), (1257, 1367, K.KEY_SEMICOLON),
        (1367, 1446, K.KEY_APOSTROPHE), (1446, 1534, K.KEY_BACKSLASH), (1534, 1630, K.KEY_ENTER)]),
    ('Z', 495, 632, 1.213, -112, [
        (100, 220, K.KEY_LEFTSHIFT), (220, 306, K.KEY_102ND), (306, 418, K.KEY_Z),
        (418, 532, K.KEY_X), (532, 646, K.KEY_C), (646, 758, K.KEY_V), (758, 871, K.KEY_B),
        (871, 982, K.KEY_N), (982, 1093, K.KEY_M), (1093, 1205, K.KEY_COMMA),
        (1205, 1317, K.KEY_DOT), (1317, 1425, K.KEY_SLASH), (1425, 1630, K.KEY_RIGHTSHIFT)]),
    ('BOTTOM', 358, 495, 1.16, -95, [
        (90, 213, 'FN'), (213, 330, K.KEY_LEFTCTRL), (330, 415, K.KEY_LEFTMETA),
        (415, 531, K.KEY_LEFTALT), (531, 1096, K.KEY_SPACE), (1096, 1210, K.KEY_RIGHTALT),
        (1210, 1321, K.KEY_RIGHTCTRL), (1321, 1425, K.KEY_PAGEUP), (1425, 1528, K.KEY_UP),
        (1528, 1780, K.KEY_PAGEDOWN)]),
    ('ARROWS', 0, 358, 1.13, -85, [
        (1321, 1431, K.KEY_LEFT), (1431, 1535, K.KEY_DOWN), (1535, 1780, K.KEY_RIGHT)]),
]
# Touchpad below the BOTTOM row
PAD_X_MAX = 358
PAD_SLOPE, PAD_OFFSET = 1.13, -85
PAD_LEFT, PAD_LEFT_BTN_END, PAD_RIGHT_BTN_START, PAD_RIGHT = 500, 632, 1093, 1200

# F1..F12: printed media functions without Fn, F keys with Fn held
MEDIA = {'F1': K.KEY_MUTE, 'F2': K.KEY_VOLUMEDOWN, 'F3': K.KEY_VOLUMEUP,
         'F4': K.KEY_RFKILL, 'F5': K.KEY_BRIGHTNESSDOWN, 'F6': K.KEY_BRIGHTNESSUP,
         'F7': K.KEY_SEARCH, 'F8': K.KEY_CONFIG, 'F9': K.KEY_PREVIOUSSONG,
         'F10': K.KEY_PLAYPAUSE, 'F11': K.KEY_NEXTSONG, 'F12': K.KEY_SYSRQ}
FKEY = {f'F{i}': getattr(K, f'KEY_F{i}') for i in range(1, 13)}


def find_key(x, y):
    for name, xmin, xmax, slope, offset, keys in ROWS:
        if not (xmin <= x < xmax):
            continue
        px = (y - offset) / slope
        for left, right, code in keys:
            if left <= px < right:
                return code
        return None
    return None


def pad_zone(x, y):
    if x >= PAD_X_MAX:
        return None
    px = (y - PAD_OFFSET) / PAD_SLOPE
    if PAD_LEFT <= px < PAD_LEFT_BTN_END:
        return 'left'
    if PAD_LEFT_BTN_END <= px < PAD_RIGHT_BTN_START:
        return 'pad'
    if PAD_RIGHT_BTN_START <= px < PAD_RIGHT:
        return 'right'
    return None


def open_sensor():
    while True:
        for p in evdev.list_devices():
            d = evdev.InputDevice(p)
            if d.name.startswith('Goodix Capacitive'):
                return d
        time.sleep(2)


def main():
    all_keys = set(MEDIA.values()) | set(FKEY.values())
    for *_, keys in ROWS:
        all_keys |= {c for *_, c in keys if isinstance(c, int)}
    kbd = UInput({e.EV_KEY: sorted(all_keys)},
                 name='Yoga Book Halo keyboard', vendor=0x17ef, product=0x6001)
    mouse = UInput({e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT], e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL]},
                   name='Yoga Book Halo touchpad', vendor=0x17ef, product=0x6002)
    sensor = open_sensor()
    sensor.grab()  # so the desktop does not use it as a second touchscreen

    slot = 0
    touches = {}   # slot -> state
    fn_down = False

    def key(code, value):
        kbd.write(e.EV_KEY, code, value)
        kbd.syn()

    for ev in sensor.read_loop():
        if ev.type == e.EV_ABS:
            if ev.code == e.ABS_MT_SLOT:
                slot = ev.value
            elif ev.code == e.ABS_MT_TRACKING_ID:
                if ev.value >= 0:
                    touches[slot] = {'new': True, 'x': None, 'y': None, 'code': None,
                                     'mouse': None, 't0': time.monotonic(), 'moved': 0}
                else:
                    t = touches.pop(slot, None)
                    if not t:
                        continue
                    if t['code'] == 'FN':
                        fn_down = False
                    elif isinstance(t['code'], int):
                        key(t['code'], 0)
                    elif t['mouse'] in ('left', 'right'):
                        b = e.BTN_RIGHT if t['mouse'] == 'right' else e.BTN_LEFT
                        mouse.write(e.EV_KEY, b, 0); mouse.syn()
                    elif t['mouse'] == 'pad':
                        tap = time.monotonic() - t['t0'] < 0.25 and t['moved'] < 25
                        if tap and not t.get('scroll'):
                            mouse.write(e.EV_KEY, e.BTN_LEFT, 1); mouse.syn()
                            mouse.write(e.EV_KEY, e.BTN_LEFT, 0); mouse.syn()
            elif ev.code == e.ABS_MT_POSITION_X and slot in touches:
                t = touches[slot]
                if t['x'] is not None and t['mouse'] == 'pad':
                    d = ev.value - t['x']
                    if t.get('scroll'):
                        t['acc'] = t.get('acc', 0) + d
                        while abs(t['acc']) >= 40:
                            mouse.write(e.EV_REL, e.REL_WHEEL, 1 if t['acc'] > 0 else -1)
                            t['acc'] -= 40 if t['acc'] > 0 else -40
                    else:
                        mouse.write(e.EV_REL, e.REL_Y, int(-d * 2))
                    t['moved'] += abs(d)
                t['x'] = ev.value
            elif ev.code == e.ABS_MT_POSITION_Y and slot in touches:
                t = touches[slot]
                if t['y'] is not None and t['mouse'] == 'pad' and not t.get('scroll'):
                    d = ev.value - t['y']
                    mouse.write(e.EV_REL, e.REL_X, int(d * 2))
                    t['moved'] += abs(d)
                t['y'] = ev.value
        elif ev.type == e.EV_SYN and ev.code == e.SYN_REPORT:
            mouse.syn()
            for s, t in touches.items():
                if not t['new'] or t['x'] is None or t['y'] is None:
                    continue
                t['new'] = False
                code = find_key(t['x'], t['y'])
                if DEBUG:
                    print(f"x={t['x']} y={t['y']} -> {code if not isinstance(code, int) else e.KEY[code]}", flush=True)
                if code == 'FN':
                    fn_down = True
                elif isinstance(code, str):
                    code = (FKEY if fn_down else MEDIA)[code]
                if isinstance(code, int):
                    key(code, 1)
                elif code is None:
                    z = pad_zone(t['x'], t['y'])
                    t['mouse'] = z
                    if DEBUG:
                        print(f"   touchpad zone: {z}", flush=True)
                    if z in ('left', 'right'):
                        b = e.BTN_RIGHT if z == 'right' else e.BTN_LEFT
                        mouse.write(e.EV_KEY, b, 1); mouse.syn()
                    # second finger on the touchpad = scrolling
                    if z == 'pad' and any(o is not t and o['mouse'] == 'pad' and not o['new'] for o in touches.values()):
                        t['scroll'] = True
                        for o in touches.values():
                            if o['mouse'] == 'pad':
                                o['scroll'] = True
                t['code'] = code


if __name__ == '__main__':
    main()
