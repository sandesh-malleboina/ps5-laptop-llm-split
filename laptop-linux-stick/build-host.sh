#!/bin/bash
# Run as root on the PS5. Builds a bootable Fedora 45 disk image for the laptop's USB stick.
set -euo pipefail
W=/var/home/ps5/local-ai/usb
IMG=$W/laptop-fedora.img
MNT=/run/usbbuild/root
echo "=== build start $(date)"
if [ -e "$IMG" ]; then echo "image already exists: $IMG"; exit 1; fi
truncate -s 7168M "$IMG"
sfdisk -q "$IMG" <<'PT'
label: gpt
start=2048, size=1048576, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B, name="EFI"
size=2097152, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, name="boot"
type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, name="root"
PT
LOOP=$(losetup -P --find --show "$IMG"); echo "$LOOP" > $W/loopdev
cleanup() { sync; umount -R $MNT 2>/dev/null || true; losetup -d "$LOOP" 2>/dev/null || true; chown ps5:ps5 "$IMG" $W/uuid-* $W/loopdev $W/hostkey.pub 2>/dev/null || true; echo "=== cleanup done $(date)"; }
trap cleanup EXIT
udevadm settle || true; sleep 1
ls -la ${LOOP}p1 ${LOOP}p2 ${LOOP}p3
mkfs.vfat -F 32 -n USBEFI ${LOOP}p1 >/dev/null
mkfs.ext4 -q -F -L usbboot -O '^metadata_csum_seed,^orphan_file' ${LOOP}p2
mkfs.ext4 -q -F -L usbroot ${LOOP}p3
mkdir -p $MNT
mount -o noatime ${LOOP}p3 $MNT
mkdir -p $MNT/boot && mount ${LOOP}p2 $MNT/boot
mkdir -p $MNT/boot/efi && mount -o umask=0077 ${LOOP}p1 $MNT/boot/efi
blkid -s UUID -o value ${LOOP}p1 > $W/uuid-esp
blkid -s UUID -o value ${LOOP}p2 > $W/uuid-boot
blkid -s UUID -o value ${LOOP}p3 > $W/uuid-root
podman run --rm --privileged --network host --security-opt label=disable \
  -v $MNT:/target -v $W:/work registry.fedoraproject.org/fedora:45 bash /work/inside.sh
echo "=== container finished OK $(date)"
df -h $MNT $MNT/boot $MNT/boot/efi | sed 's/  */ /g'
