"""Run and capture the complete local Phase 2 verification gate."""
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    if hasattr(sys.stderr,'reconfigure'):
        sys.stderr.reconfigure(errors='replace')
    npm=shutil.which('npm.cmd' if sys.platform=='win32' else 'npm')
    node=shutil.which('node')
    if not npm or not node:
        raise SystemExit('Node/npm are required for frontend verification')
    commands=[
        [sys.executable,'-m','pip','check'],
        [sys.executable,'-m','compileall','-q','backend','scripts','tests'],
        [sys.executable,'-m','pytest','-q','--junitxml=docs/evidence/phase2-pytest.xml'],
        [npm,'--prefix','frontend','run','typecheck'],
        [npm,'--prefix','frontend','test'],
        [npm,'--prefix','frontend','run','build'],
        [node,'frontend/tests/phase2-smoke.mjs'],
        [sys.executable,'scripts/benchmark_phase2.py'],
    ]
    report={'build_id':'phase2-local-20261219','started_at':datetime.now(timezone.utc).isoformat(),'commands':[]}
    for argv in commands:
        started=datetime.now(timezone.utc).isoformat()
        result=subprocess.run(argv,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        report['commands'].append({'argv':argv,'cwd':str(ROOT),'started_at':started,
            'finished_at':datetime.now(timezone.utc).isoformat(),'exit_code':result.returncode,
            'stdout':result.stdout,'stderr':result.stderr})
        print(f"{argv[1:]}: exit {result.returncode}",flush=True)
        if result.stdout: print(result.stdout,flush=True)
        if result.stderr: print(result.stderr,flush=True)
        if result.returncode:
            report['status']='FAIL'
            report['finished_at']=datetime.now(timezone.utc).isoformat()
            (ROOT/'docs/evidence/phase2-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
            return 1
    report['status']='PASS'
    report['finished_at']=datetime.now(timezone.utc).isoformat()
    (ROOT/'docs/evidence/phase2-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Phase 2 local verification: PASS')
    return 0


if __name__=='__main__': raise SystemExit(main())
