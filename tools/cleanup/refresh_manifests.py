"""Refresh inventory after package-local metadata updates, without relabeling test times."""
from pathlib import Path
import json
from datetime import datetime,timezone
from run_p1 import ROOT,PACKAGES,make_manifest,verify_manifests,check
for name in PACKAGES:make_manifest(ROOT/name)
make_manifest(ROOT/'p0/reference')
p=ROOT/'reports/technical_cleanup_20261018/p0_p1_regression.json'
d=json.loads(p.read_text());d['active_manifests']=verify_manifests()
d['manifest_refreshed_utc']=datetime.now(timezone.utc).isoformat()
d['manifest_refresh_note']='Inventory only; original suite start/finish/results unchanged.'
p.write_text(json.dumps(d,indent=2)+'\n');check()
