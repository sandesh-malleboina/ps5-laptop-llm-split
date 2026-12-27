#!/bin/bash
# Run as root. Boots a COPY of the image in QEMU as a USB stick with UEFI Secure Boot on.
set -euo pipefail
W=/var/home/ps5/local-ai/usb; TEST=$W/test
podman rm -f usbtest >/dev/null 2>&1 || true
rm -rf $TEST; mkdir -p $TEST
cp --sparse=always $W/laptop-fedora.img $TEST/test.img; truncate -s ${GROW:-16G} $TEST/test.img
LOOP=$(losetup -P --find --show $TEST/test.img); udevadm settle || true; sleep 1
mkdir -p /run/usbbuild/tboot; mount ${LOOP}p2 /run/usbbuild/tboot
sed -i 's|^options \(.*\)$|options \1 console=ttyS0,115200|' /run/usbbuild/tboot/loader/entries/*.conf
grep -h '^options' /run/usbbuild/tboot/loader/entries/*.conf
umount /run/usbbuild/tboot; losetup -d $LOOP
podman run -d --name usbtest -e REMOVABLE=${REMOVABLE:-} --privileged --network host --security-opt label=disable -v $TEST:/t registry.fedoraproject.org/fedora:45 bash -c '
 dnf -y -q install qemu-system-x86-core edk2-ovmf >/t/dnf.log 2>&1 || { echo "qemu install failed" >> /t/dnf.log; exit 1; }
 cp /usr/share/edk2/ovmf/OVMF_VARS.secboot.fd /t/vars.fd
 ls -la /dev/kvm >> /t/dnf.log 2>&1
 exec qemu-system-x86_64 -machine q35,smm=on,accel=kvm:tcg -cpu max -m 4096 -smp 4 \
  -global driver=cfi.pflash01,property=secure,value=on \
  -drive if=pflash,format=raw,unit=0,file=/usr/share/edk2/ovmf/OVMF_CODE.secboot.fd,readonly=on \
  -drive if=pflash,format=raw,unit=1,file=/t/vars.fd \
  -drive if=none,id=stick,format=raw,file=/t/test.img \
  -device qemu-xhci,id=xhci -device usb-storage,bus=xhci.0,drive=stick${REMOVABLE:+,removable=on} \
  -netdev user,id=n0,net=169.254.1.3/16,host=169.254.1.4,hostfwd=tcp:127.0.0.1:2222-169.254.1.2:22 -device e1000e,netdev=n0 \
  -display none -serial file:/t/serial.log -monitor none 2>>/t/qemu.err'
echo "test VM container started"
