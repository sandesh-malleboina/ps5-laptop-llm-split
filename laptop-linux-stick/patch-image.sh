#!/bin/bash
# Run as root. Installs extra packages into the finished image. usage: patch-image.sh pkg...
set -euo pipefail
W=/var/home/ps5/local-ai/usb; IMG=$W/laptop-fedora.img; MNT=/run/usbbuild/root
podman rm -f usbtest >/dev/null 2>&1 || true
LOOP=$(losetup -P --find --show "$IMG"); udevadm settle || true; sleep 1
cleanup() { sync; umount -R $MNT 2>/dev/null || true; losetup -d "$LOOP" 2>/dev/null || true; }
trap cleanup EXIT
mkdir -p $MNT; mount -o noatime ${LOOP}p3 $MNT; mount ${LOOP}p2 $MNT/boot; mount -o umask=0077 ${LOOP}p1 $MNT/boot/efi
podman run --rm --privileged --network host --security-opt label=disable -v $MNT:/target registry.fedoraproject.org/fedora:45 bash -c '
  set -e; T=/target
  mount -t proc proc $T/proc; mount -t sysfs sysfs $T/sys; mount --rbind /dev $T/dev; mount -t tmpfs tmpfs $T/run
  dnf -y -q --installroot=$T --use-host-config --releasever=45 --setopt=install_weak_deps=False --setopt=tsflags=nodocs install "$@"
  rm -rf $T/var/cache/libdnf5/* || true
  chroot $T rpm -q "$@"' _ "$@"
echo "patched: $*"
