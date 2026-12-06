<!-- Testo pronto da incollare come "issue" su https://github.com/jekhor/yogabook-linux-kernel/issues/new
     (titolo nella prima riga, il resto nel corpo). In inglese. -->

Title: cht_rt5677 tested on YB1-X91F with Debian 6.12 kernel (speakers, headphones, headset mic and DMIC work)

Hi Yauhen, thank you for all the Yoga Book work.

I tested the `cht_rt5677.c` machine driver from `b4/asoc-yogabook-v4`
(commit 91a20a06633d) on a **YB1-X91F** (Windows model, BIOS 04WT22WW) with the stock
Debian 13 kernel 6.12.118, built out of tree with DKMS together with your UCM
from alsa-ucm-conf-yogabook. **Speakers, headphones, headset mic and the internal DMIC work.**

Things I needed on the X91F, in case they are useful for the series:

1. On the X91F nothing provides `speaker-enable2-gpios` and `headphone-enable-gpios`
   to the codec device, so `snd_cht_rt5677_probe()` fails on `gpiod_get()` unless
   something like your `lenovo_yb1_x91_init()` in x86-android-tablets is present.
   Same for the `ts3a227e` client (the aux device), which on the X91F is the second
   I2cSerialBus (0x3b) + second GpioInt of the `RTEK` ACPI node.
   Maybe the machine driver could treat those two GPIOs as optional, or the
   series could note the dependency on the x86-android-tablets patch.
2. The 6.12 `rt5677.c` only has `RT5677CE` in its ACPI table, so `10EC5677`
   is needed (your older commit "ALSA SOC rt5677 codec: Add 10EC5677 ACPI ID").
3. Backport notes for 6.12: `snd_soc_dapm_to_card()` does not exist there
   (`w->dapm->card`), and the FE/BE links need explicit `dpcm_playback` /
   `dpcm_capture`.

Instead of patching x86-android-tablets I used a tiny out-of-tree module that,
before the codec probes, adds the ACPI GPIO mapping (reset/LDO2/speaker-enable),
a software node with the differential properties and speaker-enable2 /
headphone-enable on the `rt5677` gpiochip, and creates the ts3a227e client.
Everything is here, with a short write-up: <LINK AL TUO REPOSITORY>

Thanks again!
