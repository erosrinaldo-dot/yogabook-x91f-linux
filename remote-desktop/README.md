# Remote desktop: KRdp on Debian 13 (Plasma 6.3)

Control the Yoga Book's Plasma Wayland session from another Linux PC, in a window,
through an SSH tunnel. Nothing here is specific to the Yoga Book except the video
encoder problem, so it may help on other Debian 13 machines too.

Tested on one pair of machines, December 2026:
server: YB1-X91F, Debian 13, KRdp 6.3.5-1, KPipeWire 6.3.6, FreeRDP 3.15;
client: Fedora 45, `xfreerdp` 3.34 (OpenH264 decoder).

## What goes wrong with the stock packages

| Symptom | Cause found here | Workaround |
|---|---|---|
| Keys do nothing or are wrong | KRdp 6.3.5 built with FreeRDP 3 reads the "key down" flag the FreeRDP 2 way and subtracts 8 from key codes that are already evdev codes | `server/krdp-6.3.5-keyboard.patch` |
| White window, client logs OpenH264 decode errors | KPipeWire opens libx264 without a frame rate; x264 announces level 6.2 and OpenH264 refuses it | `server/h264-level.c` forces level 5.1 |
| Picture freezes after some seconds (`Failed to map frame: -5`) | `h264_vaapi` on Cherry Trail (i965) fails to import some buffers | `KPIPEWIRE_FORCE_ENCODER=libx264` |
| Window sometimes stays black for the whole session | looks like a race between the portal session and the video channel | `client/rdp-delay.py` waits 2.5 s before the handshake |
| Pointer does not move with `krdpserver --plasma` | not investigated further | use the default portal mode |
| A confirmation dialog on the server at each connection | the portal asks for consent | optional, see "Unattended access" |

KDE's own code has the same keyboard fix in the Plasma 6.4 branch and later, and
current KPipeWire sets a frame rate, so **with newer packages you should not need
the patch or the shim**. Try without them first.

## Server (Debian 13)

Build the library in a throw-away container (nothing is installed on the host):

```sh
cd remote-desktop/server
podman run --rm -v "$PWD":/src:Z docker.io/library/debian:trixie bash /src/build.sh
```

Then, on the server, as the desktop user (copy `out/*` and `krdp-remote.conf` there):

```sh
sudo apt install krdp openssl

mkdir -p ~/.local/lib/krdp-fixed
cp out/libKRdp.so.6 out/h264-level.so ~/.local/lib/krdp-fixed/

mkdir -m 700 -p ~/.config/krdp-remote && cd ~/.config/krdp-remote
( umask 077
  openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=krdp" -keyout key.pem -out cert.pem
  printf 'RDP_U=%s\nRDP_P=%s\n' "$USER" "$(openssl rand -hex 16)" > credentials )
cd -

d=~/.config/systemd/user/app-org.kde.krdpserver.service.d
mkdir -p "$d" && cp krdp-remote.conf "$d/"
systemctl --user daemon-reload
systemctl --user enable --now app-org.kde.krdpserver
```

The Debian files are not modified. To undo everything, disable the service and
delete these three directories.

## Client

Needs `xfreerdp` (FreeRDP 3), Python 3 and a working SSH **key** login to the server.

```sh
client/krdp-remote user@yogabook.local
```

The window is black for the first seconds. Closing it also closes the tunnel.

## Unattended access (read before using)

By default the server shows a "Remote control requested" dialog. If nobody is
there to accept it, Plasma can pre-authorise one application:

```sh
busctl --user call org.freedesktop.impl.portal.PermissionStore \
  /org/freedesktop/impl/portal/PermissionStore org.freedesktop.impl.portal.PermissionStore \
  SetPermission sbssas kde-authorized true remote-desktop org.kde.krdpserver 1 yes
```

**This removes the consent step**: whoever can log in to KRdp sees and controls the
desktop without anyone confirming. Use it only with KRdp bound to `127.0.0.1` behind
SSH, as in `krdp-remote.conf`; never with the port open to the network. To revoke:

```sh
busctl --user call org.freedesktop.impl.portal.PermissionStore \
  /org/freedesktop/impl/portal/PermissionStore org.freedesktop.impl.portal.PermissionStore \
  DeletePermission sss kde-authorized remote-desktop org.kde.krdpserver
```

## Known limits

- `krdpserver` gets its password on the command line, so other local users of the
  *server* can see it in the process list. Fine on a single-user machine.
- The private library overrides Debian's one: after a `krdp` update, remove the
  `Environment=` lines from the drop-in and test again.
- With `xfreerdp` 3.34 the pointer position sent is one motion event behind. Not
  noticeable by hand, confusing when testing with `xdotool`.
- In automated tests typing into the Plasma launcher, with zero-length key presses,
  one letter was lost once and one repeated once. Four 68-character sentences typed
  in a normal dialog were all correct.
- Encoding is done by the CPU: fine for settings and office work, not for video.

## License

The patch follows KRdp's own license (LGPL-2.1-only or LGPL-3.0-only or
KDE-accepted). The other files: GPL-2.0-or-later.
