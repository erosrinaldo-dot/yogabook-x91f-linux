# Lenovo Yoga Book YB1-X91F (Windows model) on Debian 13

Notes and small packages that make the **Windows** Yoga Book (YB1-X91F, Atom
x5-Z8550 "Cherry Trail") usable on stock **Debian 13 "trixie" (kernel 6.12)**
without rebuilding the kernel. Everything is built with DKMS.

Tested on **one unit** (BIOS 04WT22WW), Debian 13.8, kernel 6.12.118+deb13-amd64,
KDE Plasma 6 on Wayland, December 2026.

| Part | Status |
|---|---|
| Wi-Fi (BCM4356) | works with the nvram file, see below |
| Random freezes | fixed by `intel_idle.max_cstate=1` |
| Battery / charger | works (`battery-leds-halo/`) |
| Halo keyboard | works: use jekhor's [chromiumos_touch_keyboard](https://github.com/jekhor/chromiumos_touch_keyboard) (recommended) or the small Python alternative in `halo-keyboard/` |
| Halo touchpad area | works: move, tap, two-finger scroll, left/right buttons |
| Touchscreen, pen | work out of the box |
| Speakers | **work** (`audio/`) |
| Internal microphone | works (checked by recording the speakers) |
| Headphones | **work** |
| Headset microphone | **works** |
| Suspend (s2idle) | does **not** resume: disabled |
| Remote desktop (KRdp) | works with fixes for Debian 13 (`remote-desktop/`) |

## Credits

The audio support is based on the work of **Yauhen Kharuzhy**
([jekhor/yogabook-linux-kernel](https://github.com/jekhor/yogabook-linux-kernel),
[jekhor/alsa-ucm-conf-yogabook](https://github.com/jekhor/alsa-ucm-conf-yogabook)),
who has been porting mainline Linux to the Yoga Book for years. The machine driver
`cht_rt5677.c` is his (branch `b4/asoc-yogabook-v4`); this repo only backports it
to 6.12 and adds a small module that describes the X91F hardware.
The other drivers are unmodified mainline kernel code that Debian does not enable.

## Requirements

```sh
sudo apt install linux-headers-amd64 linux-source-6.12 dkms build-essential curl patch \
     python3-evdev alsa-utils firmware-brcm80211 firmware-intel-sound
```

Secure Boot was disabled on the test unit (DKMS modules are self-signed).

## 1. Wi-Fi

The BCM4356 needs an nvram file. The one shipped in linux-firmware as
`brcm/brcmfmac4356-pcie.Intel Corporation-CHERRYVIEW D1 PLATFORM.txt` (written for
the Android YB1-X90) works. If your Debian does not have it, take it from
upstream linux-firmware and copy it also as `brcmfmac4356-pcie.txt` and
`brcmfmac4356-pcie.LENOVO-Lenovo YB1-X91F.txt` in `/lib/firmware/brcm/`.

## 2. Freezes

Add `intel_idle.max_cstate=1` to `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub`,
then `sudo update-grub`.

## 3. Battery, charger, Halo keyboard driver (`battery-leds-halo/`)

Debian's 6.12 config lacks `CONFIG_YOGABOOK`, `CONFIG_CHARGER_BQ25890`,
`CONFIG_BATTERY_BQ27XXX_I2C` and `CONFIG_LEDS_CHT_WCOVE`. The prepare script
takes these four drivers from the Debian kernel source:

```sh
sh battery-leds-halo/prepare.sh
sudo cp -r battery-leds-halo/yoga-extra-1.0 /usr/src/ && sudo dkms install yoga-extra/1.0
sudo cp battery-leds-halo/yoga-extra.conf /etc/modules-load.d/
```

`i2c-cht-wc` already instantiates the bq25892 charger and x86-android-tablets the
bq27542 fuel gauge; they only needed the drivers. `lenovo-yogabook` needs the
`pen-icon-led` from `leds-cht-wcove`, otherwise it never probes.

## 4. Halo keyboard (`halo-keyboard/`)

**Recommended:** Yauhen Kharuzhy's
[chromiumos_touch_keyboard](https://github.com/jekhor/chromiumos_touch_keyboard),
a fork of the ChromiumOS touch keyboard driver with ready layouts for the
YB1-X9x (pc104/pc105), touchpad and haptic feedback. It is more complete than
the script below, which I wrote before finding it and which is kept only as a
minimal alternative (Python, no compilation).


On the X91F the Halo is the Goodix GDIX1001 panel. With `lenovo-yogabook` loaded it
lights up, but it reports absolute touches only (and the desktop treats it as a
second touchscreen, clicking around). `halo-keyboard.py` grabs it and emits key
codes and a touchpad through uinput.

```sh
sudo install -m 755 halo-keyboard/halo-keyboard.py /usr/local/bin/halo-keyboard
sudo cp halo-keyboard/halo-keyboard.service /etc/systemd/system/
sudo systemctl enable --now halo-keyboard
```

The geometry was measured on a **Spanish** Halo, so set the keyboard layout to
`es` in the desktop. Other ISO layouts should map to the same physical keys; if
some key is off, run `halo-keyboard --debug` (stop the service first) and adjust
the numbers in `ROWS`.

## 5. Audio (`audio/`)

What was missing for the X91F on 6.12:

1. `snd-soc-rt5677` does not list the ACPI ID `10EC5677` used by the X91F
   (only `RT5677CE`) → patch 0001.
2. No Cherry Trail machine entry for RT5677 (`intel_sst_acpi: No matching machine
   driver found`) → patch 0002 adds the `cht-rt5677` entry, and the module
   `snd-soc-acpi-intel-match` is rebuilt.
3. jekhor's `cht_rt5677.c` targets a newer kernel → patch 0003
   (`snd_soc_dapm_to_card()` → `w->dapm->card`, explicit `dpcm_playback/capture`).
4. The GPIOs and the TS3A227E jack detector are only partially described by ACPI.
   `yoga-audio-quirk.c` (new) runs before the codec driver and:
   - maps the three `GpioIo` of the `RTEK` ACPI node: 0 = `realtek,reset` (active low),
     1 = `realtek,pow-ldo2`, 2 = `speaker-enable`;
   - attaches a software node with the `realtek,*-differential` properties and
     `speaker-enable2` / `headphone-enable` = pins 2 and 4 of the codec's own
     gpiochip (`rt5677`), as in jekhor's x86-android-tablets patch;
   - creates the `ts3a227e` I2C client at 0x3b (second I2cSerialBus of `RTEK`)
     with the IRQ from the second `GpioInt` of `RTEK` and `ti,micbias = 7`.

```sh
sh audio/prepare.sh            # downloads jekhor's cht_rt5677.c at a pinned commit
sudo cp -r audio/yoga-audio-1.0 /usr/src/ && sudo dkms install yoga-audio/1.0
sudo cp audio/yoga-audio.conf /etc/modprobe.d/     # load order: quirk before codec
```

Then install the UCM files from
[jekhor/alsa-ucm-conf-yogabook](https://github.com/jekhor/alsa-ucm-conf-yogabook):
copy `ucm2/cht-yogabook/` to `/usr/share/alsa/ucm2/` and create
`/usr/share/alsa/ucm2/conf.d/cht-rt5677/cht-rt5677.conf` as a symlink to
`../../cht-yogabook/cht-yogabook.conf`. Reboot. PipeWire then shows
"Stereo Speakers" and "Internal Digital Microphone on DMIC1".

These are copies of 6.12 sources: with a different kernel series they will need
to be refreshed.

## 6. Suspend

s2idle never resumed on the test unit. Disabled with
`/etc/systemd/sleep.conf.d/` (`AllowSuspend=no` …) and logind
`HandleLidSwitch=ignore`; in Plasma the lid action is set to "turn off screen".

## 7. Remote desktop (`remote-desktop/`)

Debian 13's KRdp 6.3.5 shows a black, white or frozen window and ignores the keyboard.
Causes, fixes and a client script using an SSH tunnel: see
[remote-desktop/README.md](remote-desktop/README.md).

## License

GPL-2.0 (kernel code and derived modules). `halo-keyboard.py`: GPL-2.0-or-later.
`remote-desktop/`: see its README.
