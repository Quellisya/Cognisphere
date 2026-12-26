"""Root-authorized CPU-only QA admission when user's GPU is busy at low temp.
No browser, no WebGL. Two 35s CPU windows <30%, GPU <=60C. Never touches other processes."""
from contextlib import contextmanager
from d1_browser_guard import cpu_times,sample
from pathlib import Path
import threading,time,json,_thread

def cpu_percent(previous,current):
    idle,kern,user=(b-a for a,b in zip(previous,current))
    return 100*(1-idle/(kern+user))

@contextmanager
def guard(log:Path):
    stop=threading.Event();failure=[];start=time.monotonic()
    with log.open("x",encoding="utf8",buffering=1) as out:
        def write(**kw):
            out.write(json.dumps(dict(elapsed=round(time.monotonic()-start,3),mode="CPU-only, no browser or WebGL",**kw))+"\n")
        for window in (1,2):
            start_cpu=cpu_times()
            for i in range(8):
                gpu=sample();write(window=window,devices=gpu)
                if any(g["celsius"]>60 for g in gpu):raise RuntimeError("CPU-only admission GPU temperature >60C")
                if i!=7:time.sleep(5)
            pct=cpu_percent(start_cpu,cpu_times());write(window=window,cpuPercent=pct)
            if pct>=30:raise RuntimeError("CPU-only admission load >=30%")
        def watch():
            prior=cpu_times();busy=0
            while not stop.is_set():
                try:
                    gpu=sample();now=cpu_times();pct=cpu_percent(prior,now);prior=now
                    write(active=True,devices=gpu,cpuPercent=pct)
                    if any(g["celsius"]>=78 for g in gpu):raise RuntimeError("CPU-only thermal pre-stop")
                    busy=busy+1 if pct>=45 else 0
                    if busy>=5:raise RuntimeError("CPU-only sustained extra load pre-stop")
                except Exception as exc:
                    failure.append(str(exc));write(stopped=str(exc));_thread.interrupt_main();return
                stop.wait(1)
        runner=threading.Thread(target=watch,daemon=True);runner.start()
        try:yield
        finally:
            stop.set();runner.join(6)
            if failure:raise RuntimeError(failure[0])

