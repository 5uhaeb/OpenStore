import hashlib
import subprocess
from dataclasses import replace

import pytest

from repo2app.core import RepoError
from repo2app.frameworks.api import plan
from repo2app.frameworks.contracts import BuildPlan, Command
from repo2app.frameworks.recovery import classify_failure
from repo2app.frameworks.runner import CommandResult, Worker, execute_plan, validate_plan
from repo2app.frameworks.source import relative_path, validate_source

URL = 'https://github.com/example/reviewed-app'


@pytest.fixture
def source(tmp_path):
    def git(*args):
        return subprocess.check_output(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *args], cwd=tmp_path).decode().strip()
    git('init', '-q')
    git('remote', 'add', 'origin', URL)
    (tmp_path/'LICENSE').write_text('SPDX-License-Identifier: MIT\nPermission is hereby granted, free of charge\nTHE SOFTWARE IS PROVIDED AS IS')
    (tmp_path/'README.md').write_text('Fixture only; no application build scripts executed.')
    git('add', 'LICENSE', 'README.md')
    git('commit', '-qm', 'fixture')
    return tmp_path, git('rev-parse', 'HEAD')


def native_plan(**kwargs):
    return BuildPlan('android-gradle', 'native', commands=(Command(('reviewed-tool',)),), artifact_globs=('out/*.apk',), **kwargs)


def test_source_pin_and_dirty_source(source):
    root, sha = source
    review = validate_source(root, URL, sha, 'MIT')
    assert review.license_sha256 == hashlib.sha256((root/'LICENSE').read_bytes()).hexdigest()
    assert not review.reviewed
    with pytest.raises(RepoError, match='approved commit'):
        validate_source(root, URL, '0'*40, 'MIT')
    with pytest.raises(RepoError, match='origin'):
        validate_source(root, 'https://github.com/example/other', sha, 'MIT')
    (root/'README.md').write_text('changed')
    with pytest.raises(RepoError, match='Tracked source'):
        validate_source(root, URL, sha, 'MIT')


@pytest.mark.parametrize('value', ['../x', '/x', 'a/../../x', 'a\\x', 'C:/x', 'x//y', 'x\x00'])
def test_paths(value):
    with pytest.raises(RepoError):
        relative_path(value)


def test_plan_validation(source):
    root, _ = source
    with pytest.raises(RepoError, match='working directory'):
        validate_plan(root, replace(native_plan(), commands=(Command(('tool',), cwd='missing'),)))
    with pytest.raises(RepoError, match='shell'):
        validate_plan(root, replace(native_plan(), commands=(Command(('sh', '-c', 'echo unsafe')),)))
    with pytest.raises(RepoError, match='timeouts'):
        validate_plan(root, replace(native_plan(), commands=(Command(('tool',), timeout=99999),)))


def test_execution_requires_worker_attestations(source):
    root, sha = source
    fn = lambda *args: CommandResult(0)
    with pytest.raises(RepoError, match='isolated worker'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', Worker(fn, credential_free=True))
    with pytest.raises(RepoError, match='credential-free'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', Worker(fn, reviewed_commit=sha))
    with pytest.raises(RepoError, match='unapproved'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', Worker(fn, reviewed_commit=sha, credential_free=True, environment={'API_KEY': 'not-a-key'}))


def test_external_distribution_evidence_required(source):
    root, sha = source
    p = native_plan(metadata={'distribution_checksum_source': 'reviewed-external', 'distribution_sha256': 'a'*64})
    with pytest.raises(RepoError, match='independently verify'):
        execute_plan(root, p, URL, sha, 'MIT', Worker(lambda *a: CommandResult(0), reviewed_commit=sha, credential_free=True))


def test_untracked_build_inputs_rejected(source):
    root, sha = source
    (root/'unreviewed.js').write_text('/* extra build input */')
    with pytest.raises(RepoError, match='Untracked source inputs'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', Worker(lambda *a: CommandResult(0), reviewed_commit=sha, credential_free=True))


def test_secrets_and_stale_artifact_rejected(source):
    root, sha = source
    w = Worker(lambda *a: CommandResult(0), reviewed_commit=sha, credential_free=True)
    (root/'.env').write_text('NOT_A_REAL_SECRET=fixture')
    with pytest.raises(RepoError, match='local secrets'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', w)
    (root/'.env').unlink()
    (root/'out').mkdir()
    (root/'out/stale.apk').write_bytes(b'fixture')
    with pytest.raises(RepoError, match='preexisting APK'):
        execute_plan(root, native_plan(), URL, sha, 'MIT', w)


@pytest.mark.parametrize('digest_matches', [True, False])
def test_build_does_not_imply_runtime(source, digest_matches):
    root, sha = source
    def execute(argv, cwd, env, timeout):
        assert 'API_KEY' not in env and env['CI'] == 'true'
        (root/'out').mkdir()
        (root/'out/result.apk').write_bytes(b'synthetic unit fixture, not a real APK')
        return CommandResult(0)
    def inspect(apk):
        return {'structurally_valid': True, 'signature': {'verifies': True}, 'sha256': hashlib.sha256(apk.read_bytes()).hexdigest() if digest_matches else 'wrong', 'launchable_activity': 'fixture.Main', 'permissions': []}
    report = execute_plan(root, native_plan(), URL, sha, 'MIT', Worker(execute, reviewed_commit=sha, credential_free=True), apk_inspector=inspect)
    assert report['status'] == ('verified-apk-runtime-unverified' if digest_matches else 'verification-failed')
    assert report['signature_verified'] == digest_matches
    assert not report['runtime_verified']
    assert bool(report['failure_reason']) != digest_matches
    assert report['apk_bytes'] > 0 and report['conversion_seconds'] >= 0


@pytest.mark.parametrize('missing_asset', [True, False])
def test_web_output_checked_before_packaging(source, missing_asset):
    root, sha = source
    def execute(*args):
        (root/'dist').mkdir()
        (root/'dist/index.html').write_text('<script src="app.js"></script>')
        if not missing_asset:
            (root/'dist/app.js').write_text('// unit fixture')
        return CommandResult(0)
    p = BuildPlan('vite', 'web', commands=(Command(('reviewed-tool',)),), output_dirs=('dist',))
    report = execute_plan(root, p, URL, sha, 'MIT', Worker(execute, reviewed_commit=sha, credential_free=True))
    assert report['status'] == ('failed' if missing_asset else 'compiled-web-unpackaged')
    assert report['failure_reason'] == ('web-output-validation' if missing_asset else None)
    assert not report['apk_generated'] and not report['runtime_verified']


def test_recovery_is_bounded(source):
    root, sha = source
    calls = []
    def execute(*args):
        calls.append(1)
        return CommandResult(1, 'Failed to find platforms;android-35')
    w = Worker(execute, reviewed_commit=sha, credential_free=True, recover=lambda *a: True)
    report = execute_plan(root, native_plan(requirements={'compile_sdk': 35}), URL, sha, 'MIT', w, max_recoveries=1)
    assert len(calls) == 2 and report['failure_reason'] == 'missing-sdk'
    assert not report['apk_generated']


@pytest.mark.parametrize('log,code,action', [
    ('ERESOLVE unable to resolve dependency tree', 'dependency-conflict', 'stop'),
    ('ERR_PNPM_OUTDATED_LOCKFILE', 'lockfile-mismatch', 'stop'),
    ('EBADENGINE', 'unsupported-tool-version', 'stop'),
    ('Android Gradle plugin requires Java 17', 'jdk-incompatible', 'select-jdk'),
    ('SDK location not found ANDROID_HOME', 'missing-sdk-environment', 'configure-sdk'),
    ('missing environment variable', 'application-config-required', 'stop'),
    ('unrecognized failure', 'build-failed', 'stop')])
def test_recovery_classification(log, code, action):
    result = classify_failure(log, native_plan())
    assert result.code == code and result.action == action and not result.changes_source


def test_unknown_framework(tmp_path):
    assert plan(tmp_path).status == 'unsupported'


def test_malformed_yaml_is_structured(tmp_path):
    (tmp_path/'pubspec.yaml').write_text('dependencies: [invalid')
    assert plan(tmp_path).status == 'blocked'
