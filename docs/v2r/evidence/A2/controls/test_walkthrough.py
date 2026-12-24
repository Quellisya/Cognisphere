"""CPU-only verifier and plan guard; fixtures used here are not visual evidence."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib
import walkthrough as w


def fixture_png():
    def chunk(typ,b):
        return struct.pack(">I",len(b))+typ+b+struct.pack(">I",zlib.crc32(typ+b))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",2,1,8,2,0,0,0))+chunk(
        b"IDAT",zlib.compress(b"\x00\x25\x4a\x60\xb4\xd8\xda"))+chunk(b"IEND",b"")


class Evidence(unittest.TestCase):
    def setUp(self):
        self.out=tempfile.TemporaryDirectory(prefix="a2-control-cpu-")
        self.addCleanup(self.out.cleanup)
        self.p=Path(self.out.name)
        self.continuous=self.p/"continuous";self.continuous.mkdir()
        self.rows={}
        for i,key in enumerate(w.IDS,1):
            p=self.p/(key+".png");r=fixture_png();p.write_bytes(r)
            self.rows[key]={"browserTarget":"fixture-only","ms":i*20,"file":p.name,
                            "pngSha256":hashlib.sha256(r).hexdigest(),"viewport":[2,1]}
        self.frames=[]
        for i in range(1,26):
            p=self.continuous/("%06d.jpg" % i);r=b"\xff\xd8"+bytes([i]);p.write_bytes(r)
            self.frames.append({"ms":i*10,"file":p.name,"sha256":hashlib.sha256(r).hexdigest()})
        self.stream={"frames":25,"firstMs":10,"lastMs":250,"largestGapMs":10}
        self.data={"complete":True,"status":"technical-capture-only","browserTarget":"fixture-only",
                   "shots":self.rows,"stream":self.stream}
        self.save()

    def save(self):
        w.dump(self.p/"walkthrough-evidence.json",self.data)
        w.dump(self.continuous/"frames.json",{"browserTarget":"fixture-only","format":"jpeg","frames":self.frames})

    def test_complete_sequence_and_partial_rejected(self):
        self.assertEqual(w.verify(self.p)["shots"],12)
        self.assertIsNone(w.verify(self.p)["creatorDecision"])
        self.data["complete"]=False;self.save()
        with self.assertRaisesRegex(RuntimeError,"incomplete"):w.verify(self.p)

    def test_rewritten_capture_rejected(self):
        (self.p/"V05.png").write_bytes(fixture_png()+b"copy")
        with self.assertRaisesRegex(RuntimeError,"changed"):w.verify(self.p)

    def test_wrong_window_duplicate_or_gap_rejected(self):
        self.rows["V08"]["browserTarget"]="other"
        self.save()
        with self.assertRaisesRegex(RuntimeError,"different browser"):w.verify(self.p)
        self.rows["V08"]["browserTarget"]="fixture-only"
        self.frames[11]["ms"]=1190;self.save()
        with self.assertRaisesRegex(RuntimeError,"reordered stream"):w.verify(self.p)

    def test_plan_requires_native_platform_and_complete_twelve(self):
        p=w.read_plan()
        self.assertEqual(w.IDS,tuple(x["id"] for x in p["shots"]))
        self.assertEqual([2560,1600],p["nativeBenchmark"])


if __name__=="__main__":
    unittest.main()
