"""Small standard-library HTTP client; sanitized errors, no credential output."""
import http.cookiejar
import json
import urllib.error
import urllib.request

from config import config, admin_url, INFRA


class ApiError(RuntimeError):
    def __init__(self, status, message):
        self.status = status
        super().__init__(f'HTTP {status}: {message}')


class Client:
    def __init__(self, base, token=None):
        self.base = base.rstrip('/')
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))
        self.token = token

    def request(self, method, path, body=None):
        headers = {'Accept': 'application/json', 'User-Agent': 'itmo-practice71'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers['Content-Type'] = 'application/json'
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=120) as response:
                raw = response.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            try:
                msg = json.load(error).get('message', 'Request failed')
            except (ValueError, AttributeError):
                msg = 'Request failed'
            # Avoid echoing provider request details, which may contain secrets.
            raise ApiError(error.code, str(msg)[:250]) from None

    def get(self, path):
        return self.request('GET', path)

    def post(self, path, body):
        return self.request('POST', path, body)


def n8n_client():
    cfg = config()
    client = Client(admin_url(cfg))
    # Reuse an authenticated local session instead of repeatedly hitting login
    # rate limits. This cookie jar is private and ignored by Git.
    session_path = INFRA / '.n8n.session.json'
    jar = http.cookiejar.LWPCookieJar(str(session_path))
    if session_path.exists():
        try:
            jar.load(ignore_discard=True, ignore_expires=False)
        except (OSError, http.cookiejar.LoadError):
            pass
    client.cookies = jar
    client.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    if list(jar):
        try:
            client.get('/rest/projects/personal')
            return client
        except ApiError as error:
            if error.status not in (401,403):
                raise
    client.post('/rest/login', {
        'emailOrLdapLoginId': cfg['N8N_OWNER_EMAIL'], 'password': cfg['N8N_OWNER_PASSWORD'],
    })
    from config import write_private
    write_private(session_path, '')
    jar.save(ignore_discard=True, ignore_expires=False)
    session_path.chmod(0o600)
    return client


def execution_data(value):
    """The editor REST API returns execution data in flatted wire format."""
    if not isinstance(value, str):
        return value
    entries = json.loads(value)
    # Running executions can return the empty flatted array before data is saved.
    if not entries:
        return {}
    cache = {}

    def resolve(index):
        if index in cache:
            return cache[index]
        item = entries[index]
        if isinstance(item, dict):
            result = {}
            cache[index] = result
            result.update({k: dereference(v) for k, v in item.items()})
        elif isinstance(item, list):
            result = []
            cache[index] = result
            result.extend(dereference(v) for v in item)
        else:
            result = item
            cache[index] = result
        return result

    def dereference(item):
        if isinstance(item, str):
            return resolve(int(item))
        if isinstance(item, dict):
            return {k: dereference(v) for k, v in item.items()}
        if isinstance(item, list):
            return [dereference(v) for v in item]
        return item

    return resolve(0)
