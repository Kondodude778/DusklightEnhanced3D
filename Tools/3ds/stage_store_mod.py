#!/usr/bin/env python3
"""Download and inspect a data-only Dusklight Store package for port development."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

from twilight_pack import publish

API = 'https://twilitrealm.dev/api/v1/games/dusklight/mods'
MAX_JSON = 2 * 1024 * 1024
MAX_PACKAGE = 512 * 1024 * 1024
MOD_ID = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9_]+)*')


def require_https(url):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('The Store request must use HTTPS without credentials')


class SecureRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, accept):
    require_https(url)
    request = Request(url, headers={
        'Accept': accept,
        'Accept-Encoding': 'identity',
        'User-Agent': 'Dusklight New3DS development tools',
    })
    return build_opener(SecureRedirect()).open(request, timeout=30)


def fetch_json(url):
    with fetch(url, 'application/json') as response:
        data = response.read(MAX_JSON + 1)
    if len(data) > MAX_JSON:
        raise ValueError('Store response exceeded the metadata limit')
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError('Unexpected Store metadata')
    return value


def detail_for(mod_id):
    if len(mod_id) > 128 or not MOD_ID.fullmatch(mod_id):
        raise ValueError('Invalid Dusklight mod ID')
    detail = fetch_json(f'{API}/{quote(mod_id, safe="")}')
    if detail['id'] != mod_id:
        raise ValueError('Store metadata belongs to a different mod')
    if detail['contains_native_code'] is not False or detail['service_imports'] or detail['mod_abi'] is not None:
        raise ValueError('This package requires native code or desktop mod services')
    version = detail['version']
    if not isinstance(version, str) or not version:
        raise ValueError('Invalid Store package version')
    download = detail['download']
    require_https(download['url'])
    if type(download['size']) is not int or not 0 < download['size'] <= MAX_PACKAGE:
        raise ValueError('Store package size exceeds the staging limit or is invalid')
    if not re.fullmatch(r'[0-9a-fA-F]{64}', download['sha256']):
        raise ValueError('Invalid Store package SHA-256')
    return detail


def inspect_package(path, detail):
    with ZipFile(path) as bundle:
        entries = bundle.infolist()
        if len(entries) > 32768:
            raise ValueError('Package contains too many entries')
        seen = set()
        overlays = textures = 0
        for entry in entries:
            name = entry.orig_filename
            parts = name.removesuffix('/').split('/')
            if (any(part in ('', '.', '..') for part in parts) or
                    any(ord(ch) < 32 or ord(ch) == 127 or ch in '\\:' for ch in name) or
                    stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Package contains an unsafe archive path')
            key = name.removesuffix('/').casefold()
            if key in seen:
                raise ValueError('Package contains duplicate archive paths')
            seen.add(key)
            if entry.is_dir():
                continue
            if key.startswith('lib/') or key.endswith(('.dll', '.so', '.dylib', '.3dsx', '.elf')):
                raise ValueError('Package contains native executable code')
            overlays += name.startswith('overlay/')
            textures += name.startswith('textures/')
        info = bundle.getinfo('mod.json')
        if info.file_size > 64 * 1024:
            raise ValueError('Package manifest is too large')
        manifest = json.loads(bundle.read(info))
        if (not isinstance(manifest, dict) or manifest.get('id') != detail['id'] or
                manifest.get('version') != detail['version']):
            raise ValueError('Package manifest does not match the Store listing')
    return overlays, textures


def stage(detail, output):
    if output.suffix != '.dusk' or os.path.lexists(output):
        raise ValueError('Choose a new .dusk staging path')
    output.parent.mkdir(parents=True, exist_ok=True)
    download = detail['download']
    temporary = None
    try:
        with NamedTemporaryFile(dir=output.parent, prefix='.mod-', suffix='.part',
                                delete=False) as target:
            temporary = Path(target.name)
            digest = hashlib.sha256()
            remaining = download['size']
            with fetch(download['url'], 'application/octet-stream') as response:
                while remaining:
                    chunk = response.read(min(remaining, 256 * 1024))
                    if not chunk:
                        raise ValueError('Store download ended early')
                    target.write(chunk)
                    digest.update(chunk)
                    remaining -= len(chunk)
                if response.read(1):
                    raise ValueError('Store sent more bytes than advertised')
            if digest.hexdigest() != download['sha256'].lower():
                raise ValueError('Store download SHA-256 does not match')
            target.flush()
            os.fsync(target.fileno())
        overlays, textures = inspect_package(temporary, detail)
        publish(temporary, output)
        temporary = None
        print(f'Verified {output} ({overlays} overlays, {textures} texture replacements)')
        print('Package staged for development. The 3DS game does not load .dusk packages yet.')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    listing = commands.add_parser('list', help='Browse data-only catalog entries')
    listing.add_argument('--search', default='')
    listing.add_argument('--page', type=int, default=1)
    details = commands.add_parser('info', help='Show an eligible package and its size')
    details.add_argument('id')
    download = commands.add_parser('download', help='Verify and stage one package on this computer')
    download.add_argument('id')
    download.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'list':
        if args.page < 1 or len(args.search) > 120:
            parser.error('Use a positive page number and a search of at most 120 characters')
        query = urlencode({'sort': 'downloads', 'page': args.page,
                           'include_natives': 'false', 'q': args.search})
        page = fetch_json(f'{API}?{query}')
        if page['game']['id'] != 'dusklight':
            raise ValueError('Store returned a different game')
        for entry in page['mods']:
            if entry['contains_native_code'] is False:
                print(f'{entry["id"]}\t{entry["name"]}')
    else:
        detail = detail_for(args.id)
        if args.command == 'info':
            print(f'{detail["id"]} {detail["version"]}: {detail["download"]["size"]:,} bytes')
        else:
            stage(detail, args.output.absolute())
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile) as error:
        sys.exit(f'Dusklight Store: {error}')
