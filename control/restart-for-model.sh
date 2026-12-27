#!/usr/bin/env bash
# Wait until no Claude Code session is working any more, then restart Linux straight into the kernel
# on the boot partition (warm restart: no PS5 menu, no jailbreak) and reopen the sessions at login.
#
#   restart-when-sessions-idle            wait for 10 quiet minutes, warn for 2 minutes, restart
#   restart-when-sessions-idle --now      skip the waiting (still warns for 20 seconds)
#   EXTRA_CMDLINE='...' restart-when-sessions-idle    add kernel options for this one restart (trial boot)
#   touch ~/.claude/session-restore/cancel      call it off at any time before the restart
#
# If the screen is still black or frozen 3 minutes after the restart begins, hold the power button
# and start Linux the usual way - the sessions are reopened at login either way.
set -u
D="$HOME/.claude/session-restore"; mkdir -p "$D"; LOG="$D/restart-waiter.log"; rm -f "$D/cancel"
QUIET_MIN=${QUIET_MINUTES:-10}; MAX_HOURS=${MAX_HOURS:-8}
say() { printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$LOG"; }
note() { command -v notify-send >/dev/null && notify-send -a "Claude Code" -u critical "$1" "$2" 2>/dev/null; say "$1 - $2"; }
# prints the names of sessions that are still doing something
active() {
	python3 - "$D/cpu-prev.json" <<'PYEOF'
import glob, json, os, sys, time
prev_file = sys.argv[1]
try: prev = json.load(open(prev_file))
except Exception: prev = {}
def tree_cpu(pid):
    total, todo = 0, [pid]
    while todo:
        p = todo.pop()
        try:
            for t in os.listdir(f'/proc/{p}/task'):
                todo += open(f'/proc/{p}/task/{t}/children').read().split()
            if p != pid:
                f = open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()
                total += int(f[11]) + int(f[12])
        except OSError:
            pass
    return total
now, cur, out = time.time(), {}, []
for f in glob.glob(os.path.expanduser('~/.claude/sessions/*.json')):
    try: d = json.load(open(f))
    except Exception: continue
    pid = str(d.get('pid'))
    if not os.path.exists(f'/proc/{pid}'): continue
    name = d.get('name') or d.get('sessionId', '?')[:8]
    cpu = tree_cpu(pid); cur[pid] = cpu
    logs = glob.glob(os.path.expanduser(f"~/.claude/projects/*/{d.get('sessionId')}.jsonl"))
    wrote = bool(logs) and now - os.path.getmtime(logs[0]) < 90
    # working = the model is answering, or the conversation log changed in the last 90 s,
    # or the commands it started used more than 1 s of CPU since the last look
    if d.get('status') == 'busy' or wrote or (pid in prev and cpu - prev[pid] > 100):
        out.append(name)
json.dump(cur, open(prev_file, 'w'))
# never restart under a running game or VR session
import subprocess
if subprocess.run(['pgrep', '-x', 'wivrn-server'], capture_output=True).returncode == 0 or \
   subprocess.run(['pgrep', '-f', '[r]eaper SteamLaunch'], capture_output=True).returncode == 0:
    out.append('a game or VR session')
print('; '.join(sorted(set(out))))
PYEOF
}
if [ "${1:-}" = "--check" ]; then active; exit 0; fi
if [ "${1:-}" != "--now" ]; then
	say "waiting for every Claude session to be quiet for $QUIET_MIN minutes"
	quiet=0; start=$(date +%s); active >/dev/null
	while :; do
		sleep 60
		[ -e "$D/cancel" ] && { say "cancelled"; exit 0; }
		a=$(active)
		if [ -n "$a" ]; then say "still working: $a"; quiet=0; else quiet=$((quiet + 1)); fi
		[ "$quiet" -ge "$QUIET_MIN" ] && break
		[ $(( $(date +%s) - start )) -gt $((MAX_HOURS * 3600)) ] && { note "Restart not done" "Claude sessions were still busy after $MAX_HOURS hours; nothing was restarted."; exit 1; }
	done
	note "PS5 Linux restarts in 2 minutes" "All Claude sessions are idle. Save anything open. To call it off:  touch ~/.claude/session-restore/cancel"
	for _ in $(seq 1 12); do sleep 10; [ -e "$D/cancel" ] && { say "cancelled during countdown"; exit 0; }; done
	a=$(active); [ -n "$a" ] && { say "a session woke up during the countdown ($a) - starting over"; exec "$0"; }
else
	note "PS5 Linux restarts in 20 seconds" "To call it off:  touch ~/.claude/session-restore/cancel"; sleep 20
	[ -e "$D/cancel" ] && { say "cancelled"; exit 0; }
fi
"$HOME/ps5-linux/bin/claude-sessions" save --pending >> "$LOG" 2>&1
# added for the model run: reopen only the local-AI session by itself; the full list stays in sessions-all.tsv
cp "$D/sessions.tsv" "$D/sessions-all.tsv"; grep "^e629ad49-908d-49ec-bc95-37d21f604478" "$D/sessions-all.tsv" > "$D/sessions.tsv"; say "automatic reopen limited to the local-AI session ($(wc -l < "$D/sessions.tsv") of $(wc -l < "$D/sessions-all.tsv")); full list in sessions-all.tsv"
# EXTRA_CMDLINE: kernel options added for THIS restart only (used for trial boots); cmdline.txt is not changed.
EXTRA="${EXTRA_CMDLINE:-}"
say "restarting now (kexec into /boot/efi/bzImage${EXTRA:+, one-time extra options: $EXTRA})"; sync
# A normal shutdown cannot finish while the Bluetooth driver is wedged (it blocks on a locked device),
# so: load the kernel, flush the disks, switch them read-only, then jump into the new kernel.
sudo env EXTRA="$EXTRA" bash -c '
	kexec -l /boot/efi/bzImage --initrd=/boot/efi/initrd.img --append="$(cat /boot/efi/cmdline.txt)${EXTRA:+ $EXTRA}" || exit 1
	sync; echo s > /proc/sysrq-trigger; sleep 3
	echo u > /proc/sysrq-trigger; sleep 3
	kexec -e
	sleep 20; reboot -ff'
say "kexec could not be started (exit $?)"
