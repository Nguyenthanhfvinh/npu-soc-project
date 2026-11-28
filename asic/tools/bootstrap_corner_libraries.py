"""Fetch immutable educational Nangate45 PVT data from OpenROAD's own tests.

Keep these characterization inputs separate from the canonical ORFS TT flow.
Git blob IDs verify the exact upstream bytes, not a mutable branch label.
"""
import base64
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import HERE, now, require, save

DEST=HERE/'toolchain/nangate45_corners'
REPOSITORY='The-OpenROAD-Project/OpenROAD'
BLOBS={
    'Nangate45_fast.lib':'16f6a3ef91ec031b2b5e479fae99d08e406a048b',
    'Nangate45_slow.lib':'12883370b676f53c1606dc8f05992d2d199108d6',
    'Nangate45_typ.lib':'4d416dfbb37b14759f2956ac9f5e7ab090e90c64',
}


def git_blob_sha(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    entries={}
    for name,expected in BLOBS.items():
        path=DEST/name
        url=f'https://api.github.com/repos/{REPOSITORY}/git/blobs/{expected}'
        if path.exists():
            data=path.read_bytes()
        else:
            request=urllib.request.Request(url,headers={
                'User-Agent':'NPU-SoC-educational-corner-validation',
                'Accept':'application/vnd.github+json'})
            with urllib.request.urlopen(request,timeout=120) as stream:
                response=json.load(stream)
            require(response['sha']==expected and response['encoding']=='base64', 'Unexpected upstream blob')
            data=base64.b64decode(response['content'])
            require(len(data)==response['size'], 'Incomplete upstream blob')
        require(git_blob_sha(data)==expected, 'Upstream library bytes differ: '+name)
        require(b'Nangate' in data and b'cell (' in data, 'Unexpected library payload')
        if not path.exists(): path.write_bytes(data)
        entries[name]=dict(repository=REPOSITORY,path='test/Nangate45/'+name,
            git_blob_sha1=expected,git_blob_url=url,bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest())
    record=dict(downloaded_or_verified_utc=now(),scope='Educational Nangate45 characterization; not foundry-qualified PDK',
                libraries=entries)
    save(DEST/'provenance.json',record)
    print(json.dumps(record,indent=2))


if __name__=='__main__': main()
