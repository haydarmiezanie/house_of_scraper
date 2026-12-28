"""Build dist/house-of-scraper.zip from skills/house-of-scraper.

Usage: python build_skill.py

Files are read from git (staged or committed), never from the working folder, so results
and other local files cannot end up in the package.
"""
import os
import subprocess
import zipfile

SKILL = 'skills/house-of-scraper/'
PACKAGE = 'house-of-scraper/'
OUTPUT = 'dist/house-of-scraper.zip'


def _git(*args):
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def package_files():
    """Returns {path in the package: content} for every file of the skill."""
    names = _git('ls-files', '-z', '--', SKILL).decode('utf-8').split('\0')
    return {PACKAGE + name[len(SKILL):]: _git('show', f':{name}') for name in names if name}


def main():
    files = package_files()
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with zipfile.ZipFile(OUTPUT, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, content in files.items():
            package.writestr(name, content)
    print(f'{OUTPUT}: {len(files)} files, {sum(map(len, files.values())) // 1024} KB unpacked')


if __name__ == '__main__':
    main()
