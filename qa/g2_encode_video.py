"""Offline actual-screen recorder encoder.
Transforms recorded Chrome CDP JPEG frame stream to silent MP4; no generated
frames, UI overlays, music, internet or screenshots-as-animation. Letterboxes
during genuine viewport changes. Each presentation frame references the
latest actual source event at that time. Original JPEG archives are retained.
"""
from pathlib import Path
import argparse,hashlib,json,math,zipfile
import cv2,numpy as np
from hashlib import sha256

def encode(file):
    out=file.with_name(file.name.replace('-raw-screencast.zip','-actual-silent.mp4'))
    with zipfile.ZipFile(file,'r') as z:
        metadata=json.loads(z.read('frames.json'));rows=metadata['rawFrames']
        assert len(rows)>=1 and not metadata['errors']
        start=rows[0]['captureElapsedMs'];times=[(float(r['captureElapsedMs'])-start)/1000 for r in rows]
        assert all(b>=a for a,b in zip(times,times[1:]))
        ts=[r['browserTimestamp'] for r in rows if r['browserTimestamp'] is not None]
        browser_monotonic=not ts or all(b>=a for a,b in zip(ts,ts[1:]))
        # Capture monotonic arrival order is the actual recording clock. CDP
        # browser timestamps are retained separately and may reset after nav.
        fps=15;duration=max(times[-1]+1/fps,(metadata['durationMs']-start)/1000)
        count=max(1,math.ceil(duration*fps));size=(1120,630)
        writer=cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),fps,size)
        assert writer.isOpened(),'local silent MP4 encoder unavailable'
        def read(r):
            raw=z.read(r['file']);assert sha256(raw).hexdigest()==r['sha256'] and len(raw)==r['bytes']
            q=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
            assert q is not None and q.ndim==3
            h,w=q.shape[:2];scale=min(size[0]/w,size[1]/h)
            q=cv2.resize(q,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
            h,w=q.shape[:2];frame=np.zeros((size[1],size[0],3),dtype=np.uint8);y=(size[1]-h)//2;x=(size[0]-w)//2
            frame[y:y+h,x:x+w]=q;return frame
        source_idx,frame=0,read(rows[0]);mapping=[];seen={0}
        try:
            for i in range(count):
                at=i/fps
                while source_idx+1<len(rows) and times[source_idx+1]<=at:
                    source_idx+=1;frame=read(rows[source_idx]);seen.add(source_idx)
                writer.write(frame);mapping.append(source_idx)
        finally:writer.release()
        # Verify all raw frame bytes, even when capture slightly faster than
        # the presentation FPS and multiple frames share a presentation tick.
        for i,row in enumerate(rows):
            if i not in seen:assert sha256(z.read(row['file'])).hexdigest()==row['sha256']
    reader=cv2.VideoCapture(str(out));assert reader.isOpened()
    got_fps=reader.get(cv2.CAP_PROP_FPS);got_count=round(reader.get(cv2.CAP_PROP_FRAME_COUNT))
    assert abs(got_fps-fps)<.05 and got_count==count
    distinct=set()
    for ix in {0,count//2,count-1}:
        reader.set(cv2.CAP_PROP_POS_FRAMES,ix);ok,frame=reader.read();assert ok and frame.shape[:2]==(size[1],size[0]);distinct.add(sha256(frame.tobytes()).hexdigest())
    reader.release()
    if len(rows)>=10:assert len(distinct)>1,'interactive segment had no decoded visual changes'
    changed=len(distinct)>1
    return dict(name=metadata['segment'],rawArchive=file.name,rawArchiveSha256=sha256(file.read_bytes()).hexdigest(),video=out.name,videoSha256=sha256(out.read_bytes()).hexdigest(),sourceActualJPEGFrames=len(rows),presentedFrames=count,fps=fps,actualCaptureDurationMs=metadata['durationMs'],encodedDurationSeconds=count/fps,presentationMapping=mapping,decodedVisualChangeInSamples=changed,sourceBrowserTimestampMonotonic=browser_monotonic,frameSize=list(size),audioTrack='none; VideoWriter writes video stream only',method='actual Chrome screencast frames in timestamp order, preserve elapsed time; duplicate final/unchanged source frame only during real gaps; genuine viewport letterbox')

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();out=a.output.resolve();files=sorted((out/'videos').glob('*-raw-screencast.zip'));assert files
    report=[encode(f) for f in files];(out/'video-encoding-verified.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    files=sorted(p for p in out.rglob('*') if p.is_file() and p.name!='SHA256SUMS.txt')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}\n' for p in files),'utf8')
    print(json.dumps([{'name':r['name'],'actualFrames':r['sourceActualJPEGFrames'],'videoFrames':r['presentedFrames'],'duration':r['encodedDurationSeconds'],'sha':r['videoSha256']} for r in report],ensure_ascii=False))
if __name__=='__main__':main()