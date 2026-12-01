"""Create a source release ZIP and SHA-256 manifest; no GitHub writes.

Uses Git's tracked/nonignored file list so virtualenvs, model weights, caches and
preview/runtime output cannot enter the release. Run after all validation finishes.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
paths=sorted(set(subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0'))-{''})
files=[path for path in paths if (ROOT/path).is_file() and path!='MANIFEST.json']
manifest={'version':'0.3.0','base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
          'files':[{'path':path,'bytes':(ROOT/path).stat().st_size,'sha256':hashlib.sha256((ROOT/path).read_bytes()).hexdigest()} for path in files]}
(ROOT/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
destination=ROOT/'dist'/'Influence_Observatory_v0.3.0.zip'
destination.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as bundle:
    for path in sorted(files+['MANIFEST.json']):
        entry=zipfile.ZipInfo('influence-observatory/'+path,date_time=(2026,12,2,0,0,0))
        entry.compress_type=zipfile.ZIP_DEFLATED
        entry.external_attr=0o644<<16
        bundle.writestr(entry,(ROOT/path).read_bytes())
with zipfile.ZipFile(destination) as bundle:
    assert bundle.testzip() is None
    for row in manifest['files']:
        assert hashlib.sha256(bundle.read('influence-observatory/'+row['path'])).hexdigest()==row['sha256']
print(f'{destination}: {destination.stat().st_size:,} bytes; {len(files)+1} files; manifest verified')
