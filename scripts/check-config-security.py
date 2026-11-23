#!/usr/bin/env python3
"""Check public configuration examples and the Git index without printing secrets."""
import subprocess, sys
from pathlib import Path
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
allowed={'app.environment','app.config-source','app.service-notice',
         'app.repair.submissions-enabled','spring.datasource.hikari.maximum-pool-size'}
try:
    paths=subprocess.check_output(['git','-c','safe.directory='+str(root),'-C',str(root),
                                  'ls-files','-z'],stderr=subprocess.DEVNULL).decode().split('\0')
    assert not any(Path(p).name.startswith('.env') and Path(p).name!='.env.example' for p in paths if p)
    files=list((root/'config/nacos').glob('*/*.properties'))
    assert len(files)==15
    for path in files:
        for line in path.read_text(encoding='utf-8').splitlines():
            if line and not line.startswith('#'):
                assert '=' in line and line.split('=',1)[0] in allowed
    ignored=subprocess.run(['git','-c','safe.directory='+str(root),'-C',str(root),
                            'check-ignore','--quiet','.env'],capture_output=True)
    assert ignored.returncode==0
    example=(root/'.env.example').read_text(encoding='utf-8')
    for key in ['JWT_SECRET','NACOS_PASSWORD','INTERNAL_API_KEY','USER_DB_PASSWORD',
                'CONFIG_TEST_DB_PASSWORD','CONFIG_TEST_ROOT_PASSWORD']:
        value=next(line.split('=',1)[1] for line in example.splitlines() if line.startswith(key+'='))
        assert value.startswith('replace_')
    print('GIT_ENV_TRACKING=PASS (.env is not tracked)')
    print('GIT_IGNORE=PASS (.env is ignored)')
    print('NACOS_PUBLIC_EXAMPLES=PASS (15 files; non-sensitive keys only)')
    print('ENV_EXAMPLE=PASS (passwords and signing keys are placeholders)')
    print('CONFIG_SECURITY=PASS')
except Exception as error:
    print('CONFIG_SECURITY=FAIL; '+type(error).__name__)
    sys.exit(1)
