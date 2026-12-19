"""Run and capture the Phase 1 local regression and production smoke gate."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main() -> int:
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    npm=shutil.which('npm.cmd' if sys.platform=='win32' else 'npm')
    node=shutil.which('node')
    if not npm or not node:
        raise SystemExit('npm and node are required for the frontend gate')
    commands=[
        [sys.executable,'-m','pytest','-q','--junitxml=docs/evidence/phase1-pytest.xml'],
        [npm,'--prefix','frontend','run','typecheck'],
        [npm,'--prefix','frontend','test'],
        [npm,'--prefix','frontend','run','build'],
        [node,'frontend/tests/phase1-smoke.mjs'],
    ]
    report={'build_id':'phase1-local-20261219','started_at':datetime.now(timezone.utc).isoformat(),'commands':[]}
    for argv in commands:
        result=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=240)
        report['commands'].append({'argv':argv,'cwd':str(ROOT),'executed_at':datetime.now(timezone.utc).isoformat(),
                                   'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
        print(f'{argv[1:]}: exit {result.returncode}',flush=True)
        if result.stdout: print(result.stdout,flush=True)
        if result.stderr: print(result.stderr,flush=True)
    report['finished_at']=datetime.now(timezone.utc).isoformat()
    report['status']='PASS' if all(item['exit_code']==0 for item in report['commands']) else 'FAIL'
    evidence=ROOT/'docs'/'evidence'/'phase1-verification.json'
    evidence.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f"Phase 1 verification: {report['status']} ({evidence.relative_to(ROOT)})")
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__': raise SystemExit(main())
