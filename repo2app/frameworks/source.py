"""Pinned Git source and license preflight. Does not execute repository code."""
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..core import HEX_SHA, REDISTRIBUTABLE, RepoError, parse_repo_url

MAX_MANIFEST = 1024 * 1024


def relative_path(value, *, allow_root=True):
    if value == '.' and allow_root:
        return value
    if (not isinstance(value, str) or not value or '\\' in value or '\x00' in value
            or PurePosixPath(value).is_absolute() or any(p in {'', '.', '..'} for p in value.split('/'))
            or not re.fullmatch(r'[A-Za-z0-9_@.+/-]+', value)):
        raise RepoError('Unsafe project-relative path')
    return value


def bounded_text(root, name):
    root = Path(root).resolve()
    relative_path(name, allow_root=False)
    path = root / name
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise RepoError('Source symlinks and path escapes require review')
    if not path.is_file():
        return ''
    if path.stat().st_size > MAX_MANIFEST:
        raise RepoError('Build manifest exceeds size limit')
    return path.read_text(encoding='utf-8-sig')


def _git(root, *args):
    env = {k: v for k, v in os.environ.items() if k in {'PATH', 'SystemRoot', 'WINDIR', 'TEMP', 'TMP'}}
    result = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null',
                             '-c', 'core.untrackedCache=false', *args], cwd=root, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
    if result.returncode:
        raise RepoError('Git source validation failed; use a clean pinned checkout')
    return result.stdout


def _license_matches(identifier, content):
    text = content.lower()
    spdx = re.search(r'spdx-license-identifier:\s*([^\s]+)', text)
    if spdx and spdx.group(1) == identifier.lower():
        return True
    if identifier == 'MIT':
        return 'permission is hereby granted, free of charge' in text and 'the software is provided' in text
    if identifier == 'Apache-2.0':
        return 'apache license' in text and 'version 2.0' in text and 'terms and conditions' in text
    if identifier.startswith('BSD-'):
        return 'redistribution and use in source and binary forms' in text and 'this software is provided' in text
    if identifier == 'ISC':
        return 'permission to use, copy, modify, and/or distribute' in text and 'the software is provided' in text
    return False


def require_clean_inputs(root):
    """Reject extra untracked build inputs; generated ignored caches are worker-owned."""
    if _git(root, 'ls-files', '--others', '--exclude-standard', '-z').strip(b'\x00'):
        raise RepoError('Untracked source inputs require a clean worker checkout and another review')


@dataclass(frozen=True)
class SourceReview:
    repository: str
    commit: str
    license: str
    license_file: str
    license_sha256: str
    tree: str
    reviewed: bool = False


def validate_source(root, repository, commit, license_id, *, reviewed=False):
    """Require exact origin/commit/clean tracked files and local license evidence.

    License recognition is a preflight, not a legal redistribution approval.
    ``reviewed`` must be an operator's explicit review of this exact commit.
    """
    parse_repo_url(repository)
    if not HEX_SHA.fullmatch(commit) or license_id not in REDISTRIBUTABLE:
        raise RepoError('Recognized license and full reviewed source SHA required')
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise RepoError('Choose a regular pinned checkout')
    root = root.resolve()
    if _git(root, 'rev-parse', '--show-toplevel').decode().strip().replace('\\', '/').lower() != str(root).replace('\\', '/').lower():
        raise RepoError('Source root must be the Git checkout root')
    if _git(root, 'rev-parse', 'HEAD').decode().strip() != commit:
        raise RepoError('Checkout does not match the approved commit')
    origin = _git(root, 'config', '--get', 'remote.origin.url').decode().strip()
    if parse_repo_url(origin) != parse_repo_url(repository):
        raise RepoError('Checkout origin does not match approved repository')
    if _git(root, 'status', '--porcelain', '--untracked-files=no').strip():
        raise RepoError('Tracked source changes require another review')
    entries = _git(root, 'ls-tree', '-rz', '--full-tree', 'HEAD').split(b'\x00')
    if len(entries) > 50001:
        raise RepoError('Repository exceeds source-tree limit')
    tracked = set()
    for entry in filter(None, entries):
        metadata, raw_name = entry.split(b'\t', 1)
        mode = metadata.split()[0]
        if mode in {b'120000', b'160000'}:
            raise RepoError('Source symlinks and submodules require separate review')
        name = raw_name.decode('utf-8')
        tracked.add(name)
        if (root/name).is_symlink():
            raise RepoError('Working tree contains a source symlink')
    for name in ('LICENSE', 'LICENSE.md', 'LICENSE.txt', 'COPYING', 'COPYING.md'):
        if name in tracked:
            content = bounded_text(root, name)
            if _license_matches(license_id, content):
                return SourceReview(repository, commit, license_id, name,
                                    hashlib.sha256((root/name).read_bytes()).hexdigest(),
                                    _git(root, 'rev-parse', 'HEAD^{tree}').decode().strip(), bool(reviewed))
    raise RepoError('License text does not establish the declared SPDX identifier; manual review required')
