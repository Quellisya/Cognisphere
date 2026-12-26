"""Serial D1 browser admission and owned-browser thermal watchdog (Windows)."""
from __future__ import annotations
import ctypes, subprocess, time, threading, json, _thread
from pathlib import Path
from contextlib import contextmanager

def cpu_times():
    ticks=[ctypes.c_ulonglong() for _ in range(3)]
    if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in ticks)):
        raise OSError("GetSystemTimes failed")
    return [x.value for x in ticks]

def sample():
    text=subprocess.check_output(["nvidia-smi","--query-gpu=index,temperature.gpu,utilization.gpu","--format=csv,noheader,nounits"],text=True,timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
    devices=[dict(zip(("index","celsius","load"),map(int,line.split(",")))) for line in text.strip().splitlines()]
    if not devices:raise RuntimeError("No GPU telemetry; refuse GPU work.")
    return devices

@contextmanager
def guard(log:Path):
    """Two full 35-second windows. Never terminate user processes."""
    stop=threading.Event(); failure=[]; start=time.monotonic()
    with log.open("x",encoding="utf-8",buffering=1) as out:
        def write(**kw):out.write(json.dumps({"elapsed":round(time.monotonic()-start,3),**kw})+"\n");out.flush()
        def preflight(n):
            cpu=cpu_times(); rows=[]
            for _ in range(8):
                devices=sample();write(window=n,devices=devices);rows.extend(devices)
                if any(g["celsius"]>65 or g["load"]>=25 for g in devices):raise RuntimeError("Thermal/load preflight failed; no browser started")
                if _!=7:time.sleep(5)
            end=cpu_times()
            idle,kern,user=(b-a for a,b in zip(cpu,end))
            load=100*(1-idle/(kern+user))
            write(window=n,cpuPercent=load)
            if load>=45:raise RuntimeError("CPU preflight failed; no browser started")
        preflight(1);preflight(2)
        def watch():
            while not stop.is_set():
                try:
                    devices=sample();write(active=True,devices=devices)
                    peak=max(x["celsius"] for x in devices)
                    if peak>=78:raise RuntimeError("hard stop >=82C" if peak>=82 else "pre-stop >=78C")
                except Exception as exc:
                    failure.append(str(exc));write(stopped=str(exc));_thread.interrupt_main();return
                stop.wait(1)
        runner=threading.Thread(target=watch,daemon=True);runner.start()
        try:yield
        finally:
            stop.set();runner.join(6)
            if failure:raise RuntimeError(failure[0])

