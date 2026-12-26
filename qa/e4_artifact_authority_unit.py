"""Independent E4 artifact authority tests; synthetic bytes only, no real user data.

These fixtures are intentionally deterministic. Never fetch a repository/link,
open the user's files, or run code supplied as an artifact.
"""
import base64
import struct
import zlib
from hashlib import sha256
import unittest
from unittest.mock import patch
from uuid import uuid4
from sqlalchemy import create_engine
from fastapi import HTTPException


def b64(data):
    return base64.b64encode(data).decode('ascii')


def pdf_fixture(lines):
    """A small valid, text-bearing PDF with exact independent pages.

    No external files/fonts, renderer or subprocess needed to construct.
    Each supplied ASCII line becomes one page.
    """
    objects=[]
    pages=[4+2*i for i in range(len(lines))]
    objects.append(b'<< /Type /Catalog /Pages 2 0 R >>')
    objects.append(('<< /Type /Pages /Count %d /Kids [%s] >>'%(len(pages),' '.join(f'{i} 0 R' for i in pages))).encode())
    objects.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>')
    for page,line in zip(pages,lines):
        data=('BT /F1 12 Tf 20 100 Td (%s) Tj ET'%line.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')).encode('ascii')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 150] /Resources << /Font << /F1 3 0 R >> >> /Contents {page+1} 0 R >>'.encode())
        objects.append(b'<< /Length '+str(len(data)).encode()+b' >>\nstream\n'+data+b'\nendstream')
    raw=bytearray(b'%PDF-1.4\n');offsets=[0]
    for index,obj in enumerate(objects,1):
        offsets.append(len(raw));raw.extend(f'{index} 0 obj\n'.encode()+obj+b'\nendobj\n')
    xref=len(raw);raw.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:raw.extend(f'{offset:010d} 00000 n \n'.encode())
    raw.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(raw)


# Synthetic valid 1x1 PNG; only a reader with actual, authorized image capability
# may infer pixels. Hash/metadata alone must never be graded as readable evidence.
def png_fixture():
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\x00\xff\x00\x00'))+chunk(b'IEND',b'')

PNG=png_fixture()

