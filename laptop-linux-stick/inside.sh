#!/bin/bash
# Runs inside the Fedora 45 container: installs the system into /target and configures it.
set -euxo pipefail
T=/target; W=/work
ROOT_UUID=$(cat $W/uuid-root); BOOT_UUID=$(cat $W/uuid-boot); ESP_UUID=$(cat $W/uuid-esp)
CMDLINE="root=UUID=$ROOT_UUID ro selinux=0 amdgpu.runpm=0 consoleblank=120 console=tty0"

mkdir -p $T/proc $T/sys $T/dev $T/run $T/etc/kernel
mount -t proc proc $T/proc
mount -t sysfs sysfs $T/sys
mount --rbind /dev $T/dev
mount -t tmpfs tmpfs $T/run
echo "$CMDLINE" > $T/etc/kernel/cmdline
tr -d '-' < /proc/sys/kernel/random/uuid > $T/etc/machine-id
cat > $T/etc/fstab <<FSTAB
UUID=$ROOT_UUID /         ext4 defaults,noatime 0 1
UUID=$BOOT_UUID /boot     ext4 defaults,noatime,nofail 0 2
UUID=$ESP_UUID  /boot/efi vfat umask=0077,shortname=winnt,nofail 0 2
FSTAB

dnf -y --installroot=$T --use-host-config --releasever=45 \
  --setopt=install_weak_deps=False --setopt=tsflags=nodocs --setopt=keepcache=False \
  install --skip-unavailable \
  basesystem filesystem setup fedora-release fedora-repos bash coreutils util-linux shadow-utils sudo \
  systemd systemd-udev dbus-broker NetworkManager NetworkManager-wifi wpa_supplicant \
  openssh-server openssh-clients iproute iputils procps-ng less vim-minimal nano tar gzip xz zstd curl rsync \
  pciutils usbutils lm_sensors e2fsprogs dosfstools parted cloud-utils-growpart kbd hostname glibc-langpack-en \
  dnf5 rpm kernel kernel-modules dracut dracut-config-generic \
  grub2-efi-x64 grub2-tools grub2-tools-minimal shim-x64 grubby efibootmgr \
  linux-firmware amd-gpu-firmware amd-ucode-firmware realtek-firmware iwlwifi-mvm-firmware \
  mesa-vulkan-drivers vulkan-loader vulkan-tools libgomp libstdc++ openssl-libs zlib-ng-compat \
  htop tmux nvtop zram-generator-defaults

# --- kernel, initramfs, boot entry
KVER=$(ls $T/usr/lib/modules | sort -V | tail -n 1)
ls -la $T/boot $T/boot/loader/entries || true
if [ ! -s $T/boot/vmlinuz-$KVER ] || [ ! -s $T/boot/initramfs-$KVER.img ] || ! ls $T/boot/loader/entries/*.conf >/dev/null 2>&1; then
  chroot $T kernel-install -v add $KVER /lib/modules/$KVER/vmlinuz || true
fi
[ -s $T/boot/vmlinuz-$KVER ] || cp $T/usr/lib/modules/$KVER/vmlinuz $T/boot/vmlinuz-$KVER
[ -s $T/boot/initramfs-$KVER.img ] || chroot $T dracut --no-hostonly --force /boot/initramfs-$KVER.img $KVER
MID=$(cat $T/etc/machine-id)
if ! ls $T/boot/loader/entries/*.conf >/dev/null 2>&1; then
  mkdir -p $T/boot/loader/entries
  cat > $T/boot/loader/entries/$MID-$KVER.conf <<ENTRY
title Fedora Linux ($KVER) laptop AI worker
version $KVER
linux /vmlinuz-$KVER
initrd /initramfs-$KVER.img
options $CMDLINE
grub_users \$grub_users
grub_arg --unrestricted
grub_class fedora
ENTRY
fi

cat > $T/etc/default/grub <<'GRUBDEF'
GRUB_TIMEOUT=3
GRUB_DISTRIBUTOR="Fedora"
GRUB_DEFAULT=saved
GRUB_DISABLE_SUBMENU=true
GRUB_TERMINAL_OUTPUT="console"
GRUB_CMDLINE_LINUX="selinux=0 amdgpu.runpm=0 consoleblank=120 console=tty0"
GRUB_DISABLE_RECOVERY="true"
GRUB_ENABLE_BLSCFG=true
GRUB_DISABLE_OS_PROBER=true
GRUBDEF
chroot $T grub2-mkconfig -o /boot/grub2/grub.cfg
sed -i "s|^options .*|options $CMDLINE|" $T/boot/loader/entries/*.conf

# --- EFI partition: removable-media layout, no firmware boot entry is ever created
E=$T/boot/efi/EFI
STUB="search --no-floppy --fs-uuid --set=dev $BOOT_UUID
set prefix=(\$dev)/grub2
export \$prefix
configfile \$prefix/grub.cfg"
echo "$STUB" > $E/fedora/grub.cfg
cp $E/fedora/grubx64.efi $E/BOOT/grubx64.efi
[ -f $E/fedora/mmx64.efi ] && cp $E/fedora/mmx64.efi $E/BOOT/mmx64.efi
echo "$STUB" > $E/BOOT/grub.cfg
rm -f $E/BOOT/fbx64.efi

# --- system settings
echo laptop-ai > $T/etc/hostname
ln -sf ../usr/share/zoneinfo/Asia/Kolkata $T/etc/localtime
printf '0.0 0 0.0\n0\nLOCAL\n' > $T/etc/adjtime
chroot $T usermod -p '*' root
chroot $T useradd -m -G wheel ai
echo "ai:${STICK_PASSWORD:?set STICK_PASSWORD first}" | chroot $T chpasswd
echo 'ai ALL=(ALL) NOPASSWD:ALL' > $T/etc/sudoers.d/ai; chmod 440 $T/etc/sudoers.d/ai
install -d -m 700 $T/root/.ssh $T/home/ai/.ssh
install -m 600 $W/files/authorized_keys $T/root/.ssh/authorized_keys
install -m 600 $W/files/authorized_keys $T/home/ai/.ssh/authorized_keys
chroot $T chown -R ai:ai /home/ai/.ssh
cat > $T/etc/ssh/sshd_config.d/10-ps5link.conf <<'SSHD'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
SSHD
chroot $T ssh-keygen -A
cp $T/etc/ssh/ssh_host_ed25519_key.pub $W/hostkey.pub

cat > $T/etc/NetworkManager/system-connections/ps5-cable.nmconnection <<'NM'
[connection]
id=ps5-cable
type=ethernet
autoconnect=true
autoconnect-priority=10

[ipv4]
method=manual
address1=169.254.1.2/16
never-default=true

[ipv6]
method=link-local
NM
chmod 600 $T/etc/NetworkManager/system-connections/ps5-cable.nmconnection

mkdir -p $T/etc/systemd/logind.conf.d $T/etc/systemd/journald.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\nIdleAction=ignore\n' > $T/etc/systemd/logind.conf.d/10-worker.conf
printf '[Journal]\nSystemMaxUse=200M\n' > $T/etc/systemd/journald.conf.d/10-size.conf
chroot $T systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target

# --- llama.cpp worker
mkdir -p $T/opt/llama
cp -a $W/llama/. $T/opt/llama/
cat > $T/opt/llama/start-worker.sh <<'WORKER'
#!/bin/bash
# Starts the llama.cpp RPC worker on the RX 5600M, bound to the cable address.
cd /opt/llama || exit 1
export LD_LIBRARY_PATH=/opt/llama
ADDR=169.254.1.2
PORT=50052
EXTRA_ARGS=
[ -f /etc/llama-worker.conf ] && . /etc/llama-worker.conf
for i in $(seq 1 60); do ip -4 addr show | grep -q "inet $ADDR/" && break; sleep 2; done
LIST=$(./llama-server --list-devices 2>/dev/null)
DEV=${DEV:-$(echo "$LIST" | grep -Ei '5600|NAVI10' | head -n1 | sed -E 's/^\s*([A-Za-z0-9]+):.*/\1/')}
[ -z "$DEV" ] && DEV=$(echo "$LIST" | grep -E '^\s*Vulkan[0-9]+:' | head -n1 | sed -E 's/^\s*([A-Za-z0-9]+):.*/\1/')
echo "starting worker on device '${DEV:-default}' at $ADDR:$PORT"
exec ./ggml-rpc-server -H $ADDR -p $PORT ${DEV:+-d $DEV} $EXTRA_ARGS
WORKER
chmod +x $T/opt/llama/start-worker.sh
cat > $T/etc/systemd/system/llama-rpc.service <<'UNIT'
[Unit]
Description=llama.cpp RPC worker for the PS5 (laptop GPU)
After=network.target NetworkManager.service

[Service]
Environment=HOME=/var/lib/llama
StateDirectory=llama
ExecStart=/opt/llama/start-worker.sh
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
chroot $T systemctl enable sshd.service NetworkManager.service llama-rpc.service
chroot $T systemctl set-default multi-user.target

cat > $T/etc/issue <<'ISSUE'
\S
Laptop AI worker: Fedora on the SanDisk stick, controlled from the PS5 over the cable.
Cable address: \4   (expected 169.254.1.2)

Nothing needs to be typed here. To go back to Windows: press the power button once
(or log in as "ai", the password you set in STICK_PASSWORD, and type: sudo poweroff), then start the laptop normally.

ISSUE

# --- report
rm -rf $T/var/cache/libdnf5/* $T/var/cache/dnf/* || true
set +x
echo "=== REPORT"
echo "kernel: $KVER"
chroot $T rpm -q kernel-core kernel-modules shim-x64 grub2-efi-x64 dracut-config-generic mesa-vulkan-drivers vulkan-loader linux-firmware amd-gpu-firmware realtek-firmware openssh-server NetworkManager cloud-utils-growpart libgomp || true
echo "--- boot files"; ls -la $T/boot | grep -E 'vmlinuz|initramfs'
echo "--- entries"; for f in $T/boot/loader/entries/*.conf; do echo "## $f"; cat $f; done
echo "--- efi"; (cd $E && find . -type f | sort | xargs ls -la)
echo "--- stub"; cat $E/BOOT/grub.cfg
echo "--- initramfs has usb storage: $(chroot $T lsinitrd /boot/initramfs-$KVER.img 2>/dev/null | grep -c -E 'usb-storage|uas\.ko|xhci-pci')"
echo "--- modules"; find $T/usr/lib/modules/$KVER -name 'amdgpu.ko*' -o -name 'r8169.ko*' -o -name 'iwlmvm.ko*' -o -name 'usb-storage.ko*' | sed "s|$T||"
echo "--- firmware navi10: $(ls $T/usr/lib/firmware/amdgpu | grep -c navi10), renoir: $(ls $T/usr/lib/firmware/amdgpu | grep -c renoir), rtl_nic: $(ls $T/usr/lib/firmware/rtl_nic 2>/dev/null | wc -l)"
echo "--- enabled"; chroot $T systemctl is-enabled sshd NetworkManager llama-rpc || true
echo "--- shadow ai/root"; grep -E '^(root|ai):' $T/etc/shadow | cut -c1-14
echo "--- shim signer"; dnf -y -q install pesign >/dev/null 2>&1 && pesign -S -i $E/BOOT/BOOTX64.EFI | grep -i 'common name' || echo "pesign not available"
echo "--- grub signer"; pesign -S -i $E/BOOT/grubx64.efi 2>/dev/null | grep -i 'common name' || true
echo "--- usage"; df -h $T | tail -n 1
echo "=== INSIDE DONE"
