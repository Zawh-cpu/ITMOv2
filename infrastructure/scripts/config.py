"""Configuration helpers. Never log tokens or compose's rendered environment."""
import json
import os
from pathlib import Path
import secrets
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
INFRA = ROOT / 'infrastructure'
ALLOWED_MODELS = frozenset({'gpt-4.1-mini', 'gpt-4o-mini'})


def load_env(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        if s.startswith('export '):
            s = s[7:]
        if '=' not in s:
            raise ValueError(f'Invalid assignment in {path.name}')
        key, value = s.split('=', 1)
        values[key.strip()] = value.strip().strip('\"\'')
    return values


def config():
    values = {**load_env(ROOT / '.env'), **load_env(INFRA / '.env.local')}
    # Accept Google OAuth names used in the user's .env as Gmail aliases.
    # Canonical Gmail settings take precedence when both names are configured.
    for canonical, alias in (
        ('GMAIL_CLIENT_ID', 'GOOGLE_OAUTH_CLIENT_ID'),
        ('GMAIL_CLIENT_SECRET', 'GOOGLE_OAUTH_CLIENT_SECRET'),
        ('GMAIL_REFRESH_TOKEN', 'GOOGLE_OAUTH_REFRESH_TOKEN'),
    ):
        if not values.get(canonical) and values.get(alias):
            values[canonical] = values[alias]
    for key in ('OPENAI_API_TOKEN', 'GITHUB_REPOSITORY_LINK', 'GITHUB_REPOSITORY_TOKEN'):
        if not values.get(key):
            raise ValueError(f'{key} is missing from .env')
    values.setdefault('PRIMARY_MODEL', 'gpt-4.1-mini')
    values.setdefault('SECONDARY_MODEL', 'gpt-4o-mini')
    for key in ('PRIMARY_MODEL', 'SECONDARY_MODEL'):
        if values[key] not in ALLOWED_MODELS or 'astra' in values[key].lower():
            raise ValueError(f'{key}: model forbidden; only explicit non-Astra allowlist is accepted')
    if values['PRIMARY_MODEL'] == values['SECONDARY_MODEL']:
        raise ValueError('Two distinct models are required')
    url = urlparse(values['GITHUB_REPOSITORY_LINK'])
    parts = url.path.removesuffix('.git').strip('/').split('/')
    if url.scheme != 'https' or url.hostname != 'github.com' or len(parts) != 2 or not all(parts):
        raise ValueError('GITHUB_REPOSITORY_LINK must be https://github.com/owner/repository')
    values['REPOSITORY'] = '/'.join(parts)
    return values


def write_private(path, text):
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(text)
    path.chmod(0o600)


def save_local(values):
    current = load_env(INFRA / '.env.local')
    current.update(values)
    write_private(INFRA / '.env.local', ''.join(f'{k}={v}\n' for k, v in current.items()))


def admin_url(values):
    if values.get('N8N_SECURE_COOKIE', 'false').lower() == 'true':
        return values['N8N_PUBLIC_URL'].rstrip('/')
    return 'http://127.0.0.1:' + values.get('N8N_PORT', '5678')


def init():
    current = load_env(INFRA / '.env.local')
    root = load_env(ROOT / '.env')
    defaults = {
        'POSTGRES_PASSWORD': secrets.token_hex(24),
        'N8N_ENCRYPTION_KEY': secrets.token_hex(32),
        'N8N_RUNNERS_AUTH_TOKEN': secrets.token_hex(32),
        'N8N_OWNER_EMAIL': 'student@example.com',
        'N8N_OWNER_PASSWORD': secrets.token_urlsafe(24) + 'aA7!',
    }
    for key, value in defaults.items():
        current.setdefault(key, root.get(key, value))
    save_local(current)
    config()
    print('Local secrets initialized (0600); existing values preserved. Astra is forbidden.')


if __name__ == '__main__':
    init()
