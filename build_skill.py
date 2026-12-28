"""Build dist/house-of-scraper.zip: the agent skill together with the full toolkit.

Usage: python build_skill.py

Files are read from git (staged or committed), never from the working folder, so real cookies
in local files cannot end up in the package.
"""
import os
import subprocess
import zipfile

SKILL = 'skills/house-of-scraper/'
PACKAGE = 'house-of-scraper/'
TOOLKIT = [
    'scraper.py', 'LICENSE', 'helpers', 'platform', 'transform_code', 'cleanup_code',
    'cookies', 'headers', 'params', 'data', 'payload', 'how to',
]
OUTPUT = 'dist/house-of-scraper.zip'


def _git(*args):
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def _tracked(*paths):
    return [name for name in _git('ls-files', '-z', '--', *paths).decode('utf-8').split('\0') if name]


def package_files():
    """Returns {path in the package: content} for the skill and the toolkit."""
    files = {PACKAGE + name[len(SKILL):]: name for name in _tracked(SKILL)}
    files.update({f'{PACKAGE}toolkit/{name}': name for name in _tracked(*TOOLKIT)})
    return {target: _git('show', f':{source}') for target, source in sorted(files.items())}


def main():
    files = package_files()
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with zipfile.ZipFile(OUTPUT, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, content in files.items():
            package.writestr(name, content)
    print(f'{OUTPUT}: {len(files)} files, {sum(map(len, files.values())) // 1024} KB unpacked')


if __name__ == '__main__':
    main()
