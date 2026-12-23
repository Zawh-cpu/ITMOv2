"""Create a private backup. Restore is deliberately an explicit documented action."""
from datetime import datetime, timezone
import os
import shutil
import subprocess

from config import INFRA, ROOT

COMPOSE = ['docker', 'compose', '--env-file', '../.env', '--env-file', '.env.local']


def backup():
    os.umask(0o077)
    target = INFRA / 'backups' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    target.mkdir(parents=True, mode=0o700)
    # Stop workflow services to obtain a consistent DB + volume snapshot.
    subprocess.run(COMPOSE + ['stop', 'runners', 'n8n'], cwd=INFRA, check=True)
    try:
        with (target / 'postgres.dump').open('wb') as stream:
            subprocess.run(COMPOSE + ['exec','-T','postgres','pg_dump','-U','n8n','-d','n8n','-Fc'],
                           cwd=INFRA, stdout=stream, check=True)
        with (target / 'n8n-data.tgz').open('wb') as stream:
            subprocess.run(COMPOSE + ['run','--rm','--no-deps','--entrypoint','tar','n8n',
                                     '-C','/home/node/.n8n','-czf','-','.'],
                           cwd=INFRA, stdout=stream, check=True)
        for source, name in [(INFRA/'.env.local','infra.env.local'), (ROOT/'.env','root.env'),
                             (INFRA/'.state.json','state.json'),
                             (INFRA/'.practice72-state.json','practice72-state.json')]:
            if source.exists():
                shutil.copyfile(source, target/name)
                (target/name).chmod(0o600)
    finally:
        subprocess.run(COMPOSE + ['up','-d','--wait','n8n','runners'], cwd=INFRA, check=True)
    print('Private backup created:', target)
    print('Contains credentials and encryption key: keep outside Git and transfer securely.')


if __name__ == '__main__':
    backup()
