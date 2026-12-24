"""Reproduce a local silent MP4 from already captured A2 continuous WebP.
No simulated frames, other footage, audio or GPU rendering is added.
"""
from pathlib import Path
import argparse,hashlib
from PIL import Image
import cv2,numpy as np

p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('--source',default=str(Path(__file__).resolve().parent.parent/'A2/runtime/results/walk/continuous.webp'));a=p.parse_args()
src=Path(a.source);dst=Path(a.output);assert not dst.exists()
assert hashlib.sha256(src.read_bytes()).hexdigest()=='b5aa3e1731c3018c5402d400bce039cd38b4c4f9c4c739476ad2cb4234458f09'
cv2.setNumThreads(2);im=Image.open(src);fps=20
out=cv2.VideoWriter(str(dst),cv2.VideoWriter_fourcc(*'mp4v'),fps,im.size);assert out.isOpened()
total=n=0
for i in range(im.n_frames):
    im.seek(i);im.load();total+=int(im.info['duration']);expected=round(total*fps/1000)
    arr=cv2.cvtColor(np.asarray(im.convert('RGB')),cv2.COLOR_RGB2BGR)
    for _ in range(max(0,expected-n)):out.write(arr);n+=1
out.release()
cap=cv2.VideoCapture(str(dst));assert cap.isOpened()
assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==n
assert abs(n/cap.get(cv2.CAP_PROP_FPS)-total/1000)<.06
cap.release()
print('frames',n,'seconds',n/fps,'SHA256',hashlib.sha256(dst.read_bytes()).hexdigest())
