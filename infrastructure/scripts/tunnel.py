"""Configure a temporary local HTTPS endpoint. Use a domain+Caddy on a server."""
import re
import subprocess
import time

from config import INFRA, save_local, config

COMPOSE = ['docker', 'compose', '--env-file', '../.env', '--env-file', '.env.local']


def setup_tunnel():
    for _ in range(60):
        result = subprocess.run(COMPOSE + ['logs', '--no-color', 'tunnel'], cwd=INFRA,
                                capture_output=True, text=True, check=True)
        matches = re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com', result.stdout + result.stderr)
        if matches:
            url = matches[-1] + '/'
            break
        time.sleep(1)
    else:
        raise SystemExit('Tunnel did not provide a public URL; check compose logs tunnel')
    cfg = config()
    save_local({'N8N_PUBLIC_URL': url,
                'N8N_EDITOR_URL': 'http://localhost:' + cfg.get('N8N_PORT', '5678') + '/',
                'N8N_PROXY_HOPS': '1', 'N8N_SECURE_COOKIE': 'false'})
    subprocess.run(COMPOSE + ['up', '-d', '--wait', 'n8n', 'runners'], cwd=INFRA, check=True)
    print('Public webhook endpoint:', url)
    print('Now run: python3 scripts/provision.py --activate')


if __name__ == '__main__':
    setup_tunnel()
