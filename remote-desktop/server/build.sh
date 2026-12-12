#!/bin/bash
# Rebuilds Debian 13's KRdp library with the keyboard fix and the small
# H.264 level shim. Meant for a throw-away container, as root:
#   podman run --rm -v "$PWD":/src:Z docker.io/library/debian:trixie bash /src/build.sh
# Results: out/libKRdp.so.6 and out/h264-level.so
set -e
export DEBIAN_FRONTEND=noninteractive
sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/*.sources
apt-get update -qq
apt-get install -y -qq --no-install-recommends build-essential dpkg-dev >/dev/null
mkdir /build && cd /build
apt-get source -qq krdp=6.3.5-1
cd krdp-6.3.5
apt-get build-dep -y -qq --no-install-recommends . >/dev/null
patch -p1 < /src/krdp-6.3.5-keyboard.patch
DEB_BUILD_OPTIONS=nocheck dpkg-buildpackage -b -uc -us >/src/build.log 2>&1 || { tail -40 /src/build.log; exit 1; }
mkdir -p /src/out
cp -L "$(find debian -name libKRdp.so.6 | head -1)" /src/out/
gcc -O2 -shared -fPIC -o /src/out/h264-level.so /src/h264-level.c -ldl -l:libavutil.so.59
chmod 755 /src/out/*.so*
ls -l /src/out
