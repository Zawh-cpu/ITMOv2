"""Switch to a stable server URL; TLS is terminated by Caddy."""
import re

from config import config, save_local


if __name__ == '__main__':
    cfg = config()
    domain = cfg.get('N8N_DOMAIN', '')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]*\.[a-zA-Z]{2,}', domain) or domain.endswith('example.com'):
        raise SystemExit('Set a real N8N_DOMAIN in the repository-root .env before server startup')
    email = cfg.get('ACME_EMAIL', '')
    if '@' not in email or email.endswith('example.com'):
        raise SystemExit('Set ACME_EMAIL in .env')
    save_local({'N8N_PUBLIC_URL': 'https://' + domain + '/',
                'N8N_EDITOR_URL': 'https://' + domain + '/', 'N8N_PROXY_HOPS': '1',
                'N8N_SECURE_COOKIE': 'true'})
    print('Server HTTPS endpoint configured:', domain)
