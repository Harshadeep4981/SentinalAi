"""Run repeatable local foundation checks and preserve actual outputs/exit codes."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'docs/evidence'


def main():
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    python=sys.executable
    npm=shutil.which('npm.cmd' if sys.platform=='win32' else 'npm')
    if not npm:
        raise SystemExit('npm unavailable')
    commands=[
        [python,'-m','pip','check'],
        [python,'-m','compileall','-q','backend','scripts','tests'],
        [python,'-m','pytest','-q','--junitxml=docs/evidence/pytest.xml'],
        [npm,'--prefix','frontend','run','typecheck'],
        [npm,'--prefix','frontend','test'],
        [npm,'--prefix','frontend','run','build'],
        ['git','check-ignore','private-specs/Sentinel_AI_Master_Blueprint_v2_Final.pdf',
         'private-specs/Sentinel_AI_Blueprint_v2_Codex_Reference (1).txt','.env','.venv/test','frontend/node_modules/test'],
    ]
    report={'build_id':'phase0-local-20261219','date':'2026-12-19','commands':[]}
    for cmd in commands:
        completed=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
        item={'argv':cmd,'cwd':str(ROOT),'executed_at':datetime.now(timezone.utc).isoformat(),
              'exit_code':completed.returncode,'stdout':completed.stdout,'stderr':completed.stderr}
        report['commands'].append(item)
        print(f'{cmd[1:]}: exit {completed.returncode}',flush=True)
    files=[]
    for folder in ['backend','frontend','tests','scripts','fixtures','evaluation']:
        for path in (ROOT/folder).rglob('*'):
            if path.is_file() and not any(p in {'node_modules','dist','__pycache__','.pytest_cache'} for p in path.parts):
                files.append(path)
    for name in ['requirements-dev.txt','pytest.ini','.env.example','.gitignore']:
        files.append(ROOT/name)
    report['source_sha256']={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
    report['status']='PASS' if all(c['exit_code']==0 for c in report['commands']) else 'FAIL'
    (EVIDENCE/'foundation-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())
