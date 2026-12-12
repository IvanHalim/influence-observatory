"""Explicitly re-fetch the pinned, byte-verified convenience extract; never run on import.

Downloads only the first N complete JSONL records from each source, not full files.
Writes only after every requested extract matches the bundled SHA-256. No sampling
or completeness inference is justified by this prefix extraction.
"""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True,help='Explicit destination for verified extracts')
    args=parser.parse_args()
    source=ROOT/'data/real_world'
    card=json.loads((source/'SOURCE.json').read_text(encoding='utf-8'))
    pending=[]
    for item in card['files']:
        with urllib.request.urlopen(item['url'],timeout=60) as response:
            lines=[response.readline(2_000_000) for _ in range(item['records'])]
        if any(not line.endswith(b'\n') for line in lines):
            raise ValueError('Missing or oversized source record; no output written')
        data=b''.join(lines)
        if hashlib.sha256(data).hexdigest()!=item['sha256']:
            raise ValueError(f"Source bytes changed: {item['file']}; no output written")
        pending.append((item['file'],data))
    args.out.mkdir(parents=True,exist_ok=True)
    for name,data in pending:(args.out/name).write_bytes(data)
    for name in ('SOURCE.json','UPSTREAM_README.txt'):(args.out/name).write_bytes((source/name).read_bytes())
    print('Verified both pinned extracts. Prefix selection remains nonrepresentative.')


if __name__=='__main__':main()
