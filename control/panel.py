#!/usr/bin/env python3
"""Local AI - a small window to start, stop and watch the local model.

It only calls ~/.local/bin/ai (on / off / json / laptop / auto / chat) and shows the result,
so everything it does can also be read there.
"""
import json
import os
import sys

from PySide6.QtCore import QProcess, Qt, QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QVBoxLayout, QWidget)

AI = os.path.expanduser("~/.local/bin/ai")
SOCKET = "local-ai-panel"

GREEN, AMBER, GREY, RED = "#2e9e5b", "#d18b00", "#8a8a8a", "#c0392b"


def gib(mib):
    return "%.1f GiB" % (mib / 1024.0)


class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Local AI")
        self.setWindowIcon(QIcon.fromTheme("computer"))
        self.state = {}
        self.status_proc = None
        self.action_proc = None
        self.action_name = ""
        self.prev_written = None      # [tokens, seconds] at the previous look
        self.last_speed = None        # tokens a second of the most recent answer

        big = QFont(); big.setPointSize(22); big.setBold(True)
        mid = QFont(); mid.setPointSize(13)
        key = QFont(); key.setPointSize(13); key.setBold(True)

        root = QVBoxLayout(self); root.setContentsMargins(22, 18, 22, 18); root.setSpacing(12)

        self.head = QLabel("Checking…"); self.head.setFont(big)
        root.addWidget(self.head)
        self.sub = QLabel(""); self.sub.setFont(mid); self.sub.setStyleSheet("color:%s" % GREY)
        root.addWidget(self.sub)

        line = QFrame(); line.setFrameShape(QFrame.HLine); root.addWidget(line)

        grid = QGridLayout(); grid.setHorizontalSpacing(18); grid.setVerticalSpacing(8)
        self.rows = {}
        for i, name in enumerate(("Model", "PS5", "Laptop")):
            k = QLabel(name); k.setFont(key)
            v = QLabel("…"); v.setFont(mid); v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(k, i, 0, Qt.AlignTop); grid.addWidget(v, i, 1)
            self.rows[name] = v
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)

        line2 = QFrame(); line2.setFrameShape(QFrame.HLine); root.addWidget(line2)

        row = QHBoxLayout(); row.setSpacing(10)
        self.b_start = self._button("Start AI", self.start_ai)
        self.b_stop = self._button("Stop AI", self.stop_ai)
        self.b_laptop = self._button("Laptop to Linux", self.switch_laptop)
        for b in (self.b_start, self.b_stop, self.b_laptop):
            row.addWidget(b)
        root.addLayout(row)

        self.c_auto = QCheckBox("Start and stop the model by itself when the laptop enters or leaves its Linux")
        self.c_auto.setFont(mid); self.c_auto.clicked.connect(self.toggle_auto)
        root.addWidget(self.c_auto)
        self.c_win = QCheckBox("\"Stop AI\" also sends the laptop back to Windows")
        self.c_win.setFont(mid); self.c_win.setChecked(True)
        root.addWidget(self.c_win)

        prow = QHBoxLayout(); prow.setSpacing(18)
        pl = QLabel("Profile"); pl.setFont(key); prow.addWidget(pl)
        self.r_fast = QRadioButton("Faster code  ·  80,000-token window"); self.r_fast.setFont(mid)
        self.r_big = QRadioButton("Bigger window  ·  100,000 tokens, code about a quarter slower"); self.r_big.setFont(mid)
        self.profiles = QButtonGroup(self); self.profiles.addButton(self.r_fast); self.profiles.addButton(self.r_big)
        self.r_fast.clicked.connect(lambda: self.set_profile("fast")); self.r_big.clicked.connect(lambda: self.set_profile("big"))
        prow.addWidget(self.r_fast); prow.addWidget(self.r_big); prow.addStretch(1)
        root.addLayout(prow)

        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumBlockCount(400)
        f = QFont("monospace"); f.setPointSize(10); self.log.setFont(f)
        self.log.setPlaceholderText("Progress of the last start or stop appears here.")
        root.addWidget(self.log, 1)

        self.resize(860, 640)
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(4000)
        self.refresh()

    def _button(self, text, slot):
        b = QPushButton(text); f = QFont(); f.setPointSize(14); b.setFont(f)
        b.setMinimumHeight(52); b.clicked.connect(slot); return b

    # ---- status -------------------------------------------------------------------------
    def refresh(self):
        if self.status_proc is not None:
            return
        p = QProcess(self); self.status_proc = p
        p.finished.connect(self._status_done)
        p.errorOccurred.connect(lambda _e: self._status_failed())
        p.start(AI, ["json"])

    def _status_failed(self):
        self.status_proc = None

    def _status_done(self, *_):
        p, self.status_proc = self.status_proc, None
        if p is None:
            return
        try:
            self.state = json.loads(bytes(p.readAllStandardOutput()).decode().strip().splitlines()[-1])
        except Exception:
            return
        w = self.state.get("tps")
        if isinstance(w, list) and len(w) == 2:
            if self.prev_written and w[0] > self.prev_written[0] and w[1] > self.prev_written[1]:
                self.last_speed = (w[0] - self.prev_written[0]) / (w[1] - self.prev_written[1])
            elif self.prev_written is None and w[1] > 0:
                self.last_speed = w[0] / w[1]
            self.prev_written = w
        else:
            self.prev_written = None; self.last_speed = None
        self.paint()

    def paint(self):
        s = self.state
        working = self.action_proc is not None
        model, laptop = s.get("model"), s.get("laptop")
        if working:
            self._head("Working…  " + self.action_name, AMBER)
        elif model == "running":
            self._head("Running" + (" · %.1f tokens a second" % self.last_speed if self.last_speed else ""), GREEN)
        elif model == "starting":
            self._head("Starting…", AMBER)
        else:
            self._head("Stopped", GREY)
        self.sub.setText("Chat and agent are on the laptop's screen (icon \"Local AI chat\"). "
                         "Window: %s tokens." % format(s.get("ctx", 0), ",")
                         if model == "running" else "The model is not loaded; the PS5's memory is free for games.")

        self.rows["Model"].setText(
            ("answering a request right now" if s.get("busy") else "idle, waiting for a request") if model == "running"
            else ("loading" if model == "starting" else "not running"))
        self.rows["PS5"].setText("memory free %s   ·   graphics memory %s of %s   ·   %s °C" % (
            gib(s.get("ram_avail", 0)), gib(s.get("gtt_used", 0)), gib(s.get("gtt_total", 0)), s.get("temp", "?")))
        names = {"linux": "in Linux", "windows": "in Windows", "off": "switched off or asleep",
                 "nocable": "cable not connected"}
        t = names.get(laptop, laptop or "?")
        if laptop == "linux":
            t += "   ·   helper %s   ·   graphics memory %s of 6.0 GiB   ·   %s °C" % (
                "ready" if s.get("worker") == "active" else "not ready", gib(s.get("laptop_vram", 0)), s.get("laptop_temp", "?"))
            t += "\nchat on the laptop's screen: " + ("available" if s.get("link") else "not linked")
        self.rows["Laptop"].setText(t)

        self.b_start.setEnabled(not working and model == "stopped")
        self.b_stop.setEnabled(not working and model in ("running", "starting"))
        self.b_laptop.setEnabled(not working and laptop in ("linux", "windows"))
        self.b_laptop.setText("Laptop to Windows" if laptop == "linux" else "Laptop to Linux")
        if not self.c_auto.underMouse():
            self.c_auto.setChecked(bool(s.get("auto")))
        if not (self.r_fast.underMouse() or self.r_big.underMouse()):
            (self.r_big if s.get("profile") == "big" else self.r_fast).setChecked(True)
        self.r_fast.setEnabled(not working); self.r_big.setEnabled(not working)

    def _head(self, text, colour):
        self.head.setText("●  " + text); self.head.setStyleSheet("color:%s" % colour)

    # ---- actions ------------------------------------------------------------------------
    def run(self, name, args):
        if self.action_proc is not None:
            return
        self.action_name = name
        self.log.appendPlainText("\n--- %s ---" % name)
        p = QProcess(self); self.action_proc = p
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.readyReadStandardOutput.connect(lambda: self._out(p))
        p.finished.connect(self._action_done)
        p.start(AI, args)
        self.paint()

    def _out(self, p):
        text = bytes(p.readAllStandardOutput()).decode(errors="replace").rstrip("\n")
        if text:
            self.log.appendPlainText(text)

    def _action_done(self, code, _status):
        self.log.appendPlainText("(finished)" if code == 0 else "(stopped with a problem - see above)")
        self.action_proc = None; self.action_name = ""
        self.paint(); self.refresh()

    def start_ai(self):
        s = self.state
        if s.get("game"):
            QMessageBox.information(self, "Local AI", "A game is running on this PS5.\nClose it first, then start the model.")
            return
        closing = [n for n, k in (("Steam", "steam"), ("Chrome", "chrome")) if s.get(k)]
        if closing:
            q = QMessageBox.question(self, "Local AI", "Starting the model needs the PS5's memory.\n"
                                     "%s will be closed. Continue?" % " and ".join(closing))
            if q != QMessageBox.Yes:
                return
        self.run("starting", ["on"])

    def stop_ai(self):
        self.run("stopping", ["off"] if self.c_win.isChecked() else ["off", "--keep-laptop"])

    def switch_laptop(self):
        if self.state.get("laptop") == "linux":
            if self.state.get("model") == "running":
                q = QMessageBox.question(self, "Local AI", "The model is running and needs the laptop.\n"
                                         "Stop the model and send the laptop to Windows?")
                if q != QMessageBox.Yes:
                    return
                self.run("stopping", ["off"])
            else:
                self.run("laptop to Windows", ["laptop", "windows"])
        else:
            self.run("laptop to Linux", ["laptop", "linux"])

    def set_profile(self, name):
        if self.state.get("profile") == name:
            return
        QProcess.execute(AI, ["profile", name])
        self.state["profile"] = name
        if self.state.get("model") in ("running", "starting"):
            q = QMessageBox.question(self, "Local AI", "The new profile is used from the next start.\n"
                                     "Restart the model now? It takes about a minute and ends the running chat answer.")
            if q == QMessageBox.Yes:
                self.run("restarting with the new profile", ["restart"])
        self.refresh()

    def toggle_auto(self, on):
        QProcess.execute(AI, ["auto", "on" if on else "off"])
        self.refresh()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Local AI"); app.setDesktopFileName("local-ai")
    probe = QLocalSocket(); probe.connectToServer(SOCKET)
    if probe.waitForConnected(300):          # already open: bring that window forward instead
        probe.write(b"show"); probe.flush(); probe.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(SOCKET)
    server = QLocalServer(); server.listen(SOCKET)
    w = Panel()

    def raise_window():
        c = server.nextPendingConnection()
        if c is not None:
            c.close()
        w.showNormal(); w.raise_(); w.activateWindow()
    server.newConnection.connect(raise_window)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
