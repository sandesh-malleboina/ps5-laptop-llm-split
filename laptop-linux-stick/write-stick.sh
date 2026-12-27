#!/bin/bash
# Wipes the SanDisk stick in the laptop (Windows disk found by bus type and name) and writes the image to it.
set -uo pipefail
W=/var/home/ps5/local-ai/usb; IMG=$W/laptop-fedora.img
DD='"C:\Program Files\Git\usr\bin\dd.exe"'; SHA='"C:\Program Files\Git\usr\bin\sha256sum.exe"'
echo "=== $(date) image hash"; SUM=$(sha256sum "$IMG" | cut -c1-64); echo "$SUM"
SIZE=$(stat -c %s "$IMG"); BLOCKS=$((SIZE / 4194304)); [ $((BLOCKS * 4194304)) = "$SIZE" ] || { echo "image size not a multiple of 4 MiB"; exit 1; }
echo "=== $(date) wipe"
/var/home/ps5/laptop/psrun <<'PS' | tee $W/wipe.out
$d = @(Get-Disk | Where-Object { $_.BusType -eq 'USB' -and $_.FriendlyName -like '*SanDisk*' })
if ($d.Count -ne 1) { "ABORT: expected exactly one SanDisk USB disk, found $($d.Count)"; exit 1 }
$d = $d[0]
if ($d.IsBoot -or $d.IsSystem -or $d.Number -eq 0) { "ABORT: this looks like a system disk"; exit 1 }
if ($d.Size -lt 200GB -or $d.Size -gt 260GB) { "ABORT: unexpected size $($d.Size)"; exit 1 }
if ($d.Number -ne 1) { "ABORT: disk number is $($d.Number), expected 1"; exit 1 }
"wiping disk $($d.Number): $($d.FriendlyName), $([math]::Round($d.Size/1GB,1)) GB"
if (@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue).Count -gt 0) { Clear-Disk -Number $d.Number -RemoveData -RemoveOEM -Confirm:$false -ErrorAction Stop } else { 'already empty' }
Update-HostStorageCache
$after = Get-Disk -Number $d.Number
"after: style=$($after.PartitionStyle) offline=$($after.IsOffline) readonly=$($after.IsReadOnly) partitions=$(@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue).Count)"
if (@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue).Count -eq 0) { "WIPED OK" }
PS
grep -q 'WIPED OK' $W/wipe.out || { echo "wipe did not confirm, stopping"; exit 1; }
ssh laptop '"C:\Program Files\Git\usr\bin\cat.exe" /proc/partitions' | grep -E 'sdb' | tee $W/parts.out
grep -q -E ' 244439040 sdb$' $W/parts.out || { echo "sdb is not the 233 GB stick, stopping"; exit 1; }
[ "$(grep -c sdb $W/parts.out)" = 1 ] || { echo "sdb still has partitions, stopping"; exit 1; }
python3 -I $W/serve.py "$IMG" 8000 & SRV=$!; trap 'kill $SRV 2>/dev/null' EXIT; sleep 1
echo "=== $(date) write everything after the first MiB"
ssh -R 18080:127.0.0.1:8000 laptop "curl.exe -s \"http://127.0.0.1:18080/?skip=1048576\" | $DD of=/dev/sdb bs=4M iflag=fullblock oflag=seek_bytes seek=1048576 conv=fsync" 2>&1 | tail -n 4
echo "=== $(date) write the first MiB (partition table) last"
ssh -R 18080:127.0.0.1:8000 laptop "curl.exe -s \"http://127.0.0.1:18080/?skip=0&len=1048576\" | $DD of=/dev/sdb bs=1M iflag=fullblock conv=fsync" 2>&1 | tail -n 4
echo "=== $(date) read back $BLOCKS blocks of 4 MiB"
BACK=$(ssh laptop "$DD if=/dev/sdb bs=4M count=$BLOCKS iflag=fullblock status=none | $SHA" | cut -c1-64)
echo "image : $SUM"; echo "stick : $BACK"
[ "$SUM" = "$BACK" ] && echo "VERIFY OK" || echo "VERIFY FAILED"
echo "=== $(date) done"
