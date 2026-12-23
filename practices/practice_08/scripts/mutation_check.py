"""Prove that the UI error test detects broken rendering; always restore source."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

PRACTICE = Path(__file__).resolve().parents[1]
WEB = PRACTICE / 'argon-logistics/web'
SOURCE = WEB / 'src/components/catalog/CatalogView.tsx'
EVIDENCE = PRACTICE / 'evidence'


def run():
    npm = shutil.which('npm')
    if not npm:
        raise RuntimeError('Install Node.js >=22.12 and npm first')
    original = SOURCE.read_bytes()
    needle = b'{requestError && <Alert severity="error">'
    assert original.count(needle) == 1, 'Expected one request error rendering branch'
    command = [npm, 'test', '--', '--reporter=verbose', '-t', 'server failure remains visible and permits retry']
    try:
        SOURCE.write_bytes(original.replace(needle, b'{false && <Alert severity="error">'))
        broken = subprocess.run(command, cwd=WEB, capture_output=True, text=True, timeout=120)
        (EVIDENCE / 'mutation-broken.log').write_text(broken.stdout + broken.stderr)
    finally:
        SOURCE.write_bytes(original)
    assert broken.returncode != 0, 'Mutation survived: test did not detect missing error'
    restored = subprocess.run(command, cwd=WEB, capture_output=True, text=True, timeout=120)
    (EVIDENCE / 'mutation-restored.log').write_text(restored.stdout + restored.stderr)
    assert restored.returncode == 0, 'Restored test failed'
    assert SOURCE.read_bytes() == original
    proof = {'mutation': 'Disable request-error Alert rendering only',
             'test': 'server failure remains visible and permits retry',
             'broken_exit_code': broken.returncode, 'restored_exit_code': restored.returncode,
             'source_restored': True, 'source_sha256': hashlib.sha256(original).hexdigest()}
    (EVIDENCE / 'mutation.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    run()
