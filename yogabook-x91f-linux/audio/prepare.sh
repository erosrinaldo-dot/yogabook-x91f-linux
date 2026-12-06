#!/bin/sh
# Builds the DKMS source tree yoga-audio-1.0/ for the Lenovo Yoga Book YB1-X91F
# audio on Debian 13 (kernel 6.12).
# Needs: the linux-source-6.12 package (apt install linux-source-6.12), curl, patch.
# Usage: sh prepare.sh [/usr/src/linux-source-6.12.tar.xz]
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
TARBALL=${1:-/usr/src/linux-source-6.12.tar.xz}
OUT=$HERE/yoga-audio-1.0
# cht_rt5677.c by Yauhen Kharuzhy, branch b4/asoc-yogabook-v4, pinned commit
JEKHOR_COMMIT=91a20a06633d2846500a3ab2209d93a7916f98ad
JEKHOR_URL=https://raw.githubusercontent.com/jekhor/yogabook-linux-kernel/$JEKHOR_COMMIT/sound/soc/intel/boards/cht_rt5677.c

rm -rf "$OUT"; mkdir -p "$OUT"
TOP=$(tar -tf "$TARBALL" | head -1 | cut -d/ -f1)
tar -xf "$TARBALL" -C "$OUT" --strip-components=1 \
  "$TOP/sound/soc/codecs/rt5677.c" "$TOP/sound/soc/codecs/rt5677.h" "$TOP/sound/soc/codecs/rt5677-spi.h" \
  "$TOP/sound/soc/codecs/rl6231.h" "$TOP/sound/soc/codecs/ts3a227e.h" \
  "$TOP/sound/soc/intel/atom/sst-atom-controls.h" \
  --wildcards "$TOP/sound/soc/intel/common/soc-acpi-intel-*" "$TOP/sound/soc/intel/common/sof-function-topology-lib.*"
mkdir -p "$OUT/sound/soc/intel/boards" "$OUT/quirk"
curl -fsSL -o "$OUT/sound/soc/intel/boards/cht_rt5677.c" "$JEKHOR_URL"
for p in "$HERE"/patches/*.patch; do patch -d "$OUT" -p1 < "$p"; done
cp "$HERE/yoga-audio-quirk.c" "$OUT/quirk/"
cp "$HERE/dkms.conf" "$OUT/"
C=sound/soc/intel/common
{
  echo "ccflags-y += -I\$(src)/$C"
  echo "obj-m += quirk/yoga-audio-quirk.o"
  echo "obj-m += sound/soc/codecs/snd-soc-rt5677.o"
  echo "sound/soc/codecs/snd-soc-rt5677-y := sound/soc/codecs/rt5677.o"
  echo "obj-m += sound/soc/intel/boards/snd-soc-sst-cht-rt5677.o"
  echo "sound/soc/intel/boards/snd-soc-sst-cht-rt5677-y := sound/soc/intel/boards/cht_rt5677.o"
  echo "obj-m += $C/snd-soc-acpi-intel-match.o"
  printf "%s" "$C/snd-soc-acpi-intel-match-y :="
  (cd "$OUT/$C" && ls soc-acpi-intel-*.c sof-function-topology-lib.c) | sed "s|\.c$|.o|; s|^| $C/|" | tr -d '\n'
  echo
} > "$OUT/Kbuild"
echo "Ready: $OUT"
echo "Install:  sudo cp -r $OUT /usr/src/ && sudo dkms install yoga-audio/1.0"
