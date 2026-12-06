#!/bin/sh
# Builds the DKMS source tree yoga-extra-1.0/ with drivers that exist in the
# kernel but are not enabled in Debian 13's 6.12 kernel config:
#   lenovo-yogabook      Halo keyboard / digitizer switch and backlight (CONFIG_YOGABOOK)
#   leds-cht-wcove       PMIC LEDs, needed by lenovo-yogabook (pen icon LED)
#   bq25890_charger      charger (CONFIG_CHARGER_BQ25890)
#   bq27xxx_battery_i2c  fuel gauge (CONFIG_BATTERY_BQ27XXX_I2C)
# Usage: sh prepare.sh [/usr/src/linux-source-6.12.tar.xz]
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
TARBALL=${1:-/usr/src/linux-source-6.12.tar.xz}
OUT=$HERE/yoga-extra-1.0
rm -rf "$OUT"; mkdir -p "$OUT"
TOP=$(tar -tf "$TARBALL" | head -1 | cut -d/ -f1)
tar -xf "$TARBALL" -C "$OUT" \
  "$TOP/drivers/platform/x86/lenovo-yogabook.c" "$TOP/drivers/leds/leds-cht-wcove.c" \
  "$TOP/drivers/power/supply/bq25890_charger.c" "$TOP/drivers/power/supply/bq27xxx_battery_i2c.c"
find "$OUT/$TOP" -name '*.c' -exec mv {} "$OUT/" \;
rm -rf "${OUT:?}/$TOP"
echo "obj-m := lenovo-yogabook.o bq25890_charger.o bq27xxx_battery_i2c.o leds-cht-wcove.o" > "$OUT/Kbuild"
cp "$HERE/dkms.conf" "$OUT/"
echo "Ready: $OUT"
echo "Install:  sudo cp -r $OUT /usr/src/ && sudo dkms install yoga-extra/1.0"
echo "          sudo cp $HERE/yoga-extra.conf /etc/modules-load.d/"
