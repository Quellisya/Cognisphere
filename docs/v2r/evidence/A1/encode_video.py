"""Encode the timestamped, pixel-only Chrome screencast. Requires opencv-python + numpy."""
import argparse,bisect,json,math
from pathlib import Path
import cv2
import numpy as np
def encode(out):
    raw=out.parent/(out.name+"-private");ts=json.loads((raw/"frame-times.json").read_text(encoding="utf8"));start=ts[0]
    assert len(ts)>10 and all(a<=b for a,b in zip(ts,ts[1:]));ts=[v-start for v in ts]
    fps=12; last=math.ceil(ts[-1]*fps)+1;prev=-1;frame=None
    target=out/"first-use.webm";writer=cv2.VideoWriter(str(target),cv2.VideoWriter_fourcc(*"VP80"),fps,(1366,768))
    assert writer.isOpened(),"OpenCV build needs VP8 WebM support"
    try:
        for idx in range(last):
            source=max(0,bisect.bisect_right(ts,idx/fps)-1)
            if source!=prev:
                frame=cv2.imdecode(np.fromfile(raw/"frames"/f"{source:05d}.jpg",dtype=np.uint8),cv2.IMREAD_COLOR);assert frame.shape[:2]==(768,1366)
                prev=source
            writer.write(frame)
    finally: writer.release()
    cap=cv2.VideoCapture(str(target));decoded=0
    while True:
        ok,img=cap.read()
        if not ok: break
        assert img.shape[:2]==(768,1366);decoded+=1
    cap.release();assert decoded==last
    record={"codec":"VP8","fps":fps,"width":1366,"height":768,"screencast_frames":len(ts),"decoded_frames":decoded,"duration_s":round(decoded/fps,3),"source_elapsed_s":round(ts[-1],3),"timing":"source timestamps; held frames during stillness, no speed-up"}
    (out/"video.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8");print(record)
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("output",type=Path);encode(ap.parse_args().output.resolve())
