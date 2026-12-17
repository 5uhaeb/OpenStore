"""Worker-facing framework execution. No implicit host execution or signing.

KRON supplies a credential-free isolated executor, or explicitly attests a
reviewed test-project SHA for a non-isolated worker. Web packaging and APK
inspection reuse caller-owned integrations; never infer runtime success.
"""
import hashlib
import os
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..core import RepoError
from .contracts import BuildPlan, Command
from .recovery import classify_failure
from .source import relative_path, require_clean_inputs, validate_source


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    log: str = ''
    stop_reason: str | None = None


@dataclass
class Worker:
    """Adapter to an existing worker; executor must return CommandResult.

    Isolation is an operator/backend attestation, not something this library
    can prove from a subprocess exit code. ``reviewed_commit`` is permitted
    only for the explicitly reviewed test-project exception.
    """
    execute: object
    isolated: bool = False
    credential_free: bool = False
    reviewed_commit: str | None = None
    recover: object = None
    environment: dict = field(default_factory=dict)
    verified_distributions: tuple[str, ...] = ()


def validate_plan(root, plan):
    if not isinstance(plan, BuildPlan) or plan.status != 'ready':
        raise RepoError('Only a ready, reviewed framework plan may execute')
    root = Path(root).resolve()
    if (not plan.commands and not (plan.kind == 'web' and plan.output_dirs == ('.',))) or len(plan.commands) > 30:
        raise RepoError('Empty or excessive command plan')
    for command in plan.commands:
        if not isinstance(command, Command) or not 1 <= command.timeout <= 1800:
            raise RepoError('Commands require bounded timeouts')
        relative_path(command.cwd)
        cwd = root / command.cwd
        if cwd.is_symlink() or not cwd.resolve().is_relative_to(root) or not cwd.is_dir():
            raise RepoError('Command working directory escapes the reviewed project')
        if (not command.argv or any(not isinstance(a, str) or not a or '\x00' in a or '\n' in a for a in command.argv)
                or command.argv[0].startswith('-')):
            raise RepoError('Invalid command argument vector')
        # Shell interpreters may only launch a checked-in wrapper, never -c.
        if Path(command.argv[0]).name in {'sh', 'bash'}:
            if len(command.argv) < 2 or command.argv[1] not in {'gradlew', './gradlew'}:
                raise RepoError('Arbitrary shell command plans are forbidden')
            wrapper = cwd / 'gradlew'
            if not wrapper.is_file() or wrapper.is_symlink():
                raise RepoError('Reviewed Gradle wrapper is required')
    for path in plan.output_dirs:
        relative_path(path)
    for pattern in plan.artifact_globs:
        relative_path(pattern.replace('**', 'wildcard').replace('*', 'wildcard'))


def clean_environment(worker):
    allowed = {'PATH', 'HOME', 'JAVA_HOME', 'ANDROID_HOME', 'ANDROID_SDK_ROOT', 'GRADLE_USER_HOME',
               'npm_config_cache', 'PNPM_HOME', 'PUB_CACHE', 'FLUTTER_ROOT', 'YARN_ENABLE_SCRIPTS',
               'SystemRoot', 'WINDIR', 'TEMP', 'TMP'}
    if not worker.credential_free:
        raise RepoError('Worker must attest credential-free execution')
    if any(key not in allowed for key in worker.environment):
        raise RepoError('Worker environment includes an unapproved or credential-bearing key')
    env = {str(k): str(v) for k, v in worker.environment.items()}
    env.update(CI='true', GIT_TERMINAL_PROMPT='0', npm_config_audit='false', npm_config_fund='false')
    return env


def _no_local_secrets(root):
    excluded = {'.git', 'node_modules', '.gradle', '.dart_tool', 'build', 'dist', '.venv'}
    count = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d not in excluded]
        for name in files:
            count += 1
            if count > 50000:
                raise RepoError('Source scan exceeds limit')
            path = Path(directory) / name
            if path.is_symlink():
                raise RepoError('Unreviewed working-tree symlink')
            if (name == '.env' or (name.startswith('.env.') and not name.endswith(('.example', '.sample', '.template')))
                    or path.suffix.lower() in {'.jks', '.keystore', '.p12', '.pfx', '.pem', '.key'}):
                raise RepoError('Source contains local secrets/signing material; use a clean credential-free worker checkout')
            if name in {'.npmrc', '.yarnrc.yml', 'gradle.properties'} and path.stat().st_size < 1024 * 1024:
                if re.search(r'_authToken|_password|storePassword|keyPassword|(?:password|token)\s*[:=]', path.read_text(errors='replace'), re.I):
                    raise RepoError('Credential-bearing package/build configuration requires a separate review')


def _artifact(root, patterns):
    root = Path(root).resolve()
    found = set()
    for pattern in patterns:
        for path in root.glob(pattern):
            if path.is_file():
                if path.is_symlink() or not path.resolve().is_relative_to(root):
                    raise RepoError('Artifact path escapes the worker project')
                found.add(path.resolve())
    if len(found) != 1:
        raise RepoError('Expected exactly one APK; zero or multiple outputs require explicit variant selection')
    return found.pop()


def execute_plan(root, plan, repository, commit, license_id, worker, *, apk_inspector=None,
                 web_packager=None, hosted_packager=None, deployment_probe=None, max_recoveries=1):
    """Execute a plan with at most two authorized environmental recovery attempts.

    Web packager callback: ``(web_root: Path, source_review: SourceReview) -> Path``.
    Inspector callback: ``(apk_path: Path) -> dict`` from existing apk_inspect.
    """
    if not 0 <= max_recoveries <= 2:
        raise RepoError('Recovery budget must be 0–2')
    root = Path(root).resolve()
    reviewed = worker.reviewed_commit == commit
    source = validate_source(root, repository, commit, license_id, reviewed=reviewed)
    if not worker.isolated and not source.reviewed:
        raise RepoError('Untrusted repository scripts require an isolated worker; reviewed test SHA required otherwise')
    env = clean_environment(worker)
    _no_local_secrets(root)
    validate_plan(root, plan)
    if (plan.metadata.get('distribution_checksum_source') == 'reviewed-external'
            and plan.metadata.get('distribution_sha256') not in worker.verified_distributions):
        raise RepoError('Worker must independently verify the externally pinned Gradle distribution before execution')
    required_env = plan.requirements.get('environment', {})
    if any(env.get(k) != str(v) for k, v in required_env.items()):
        raise RepoError('Worker environment does not satisfy the adapter requirements')
    # An old APK or dist directory must never be reported as a new conversion.
    if plan.kind == 'web' and plan.commands:
        if any((root/p).exists() for p in plan.output_dirs):
            raise RepoError('Use a clean checkout without preexisting web output directories')
    elif plan.kind != 'web' and any(any(root.glob(pattern)) for pattern in plan.artifact_globs):
        raise RepoError('Use a clean checkout without preexisting APK artifacts')
    require_clean_inputs(root)
    report = {'framework': plan.framework, 'source': asdict(source), 'status': 'failed',
              'commands': [], 'recoveries': [], 'runtime_verified': False, 'runtime_status': 'unverified',
              'isolation': 'worker-attested' if worker.isolated else 'explicitly-reviewed-test-project',
              'apk_generated': False, 'signature_verified': False, 'permissions': None,
              'launchable_activity': None, 'failure_reason': None}
    start = time.monotonic()
    try:
        for command in plan.commands:
            while True:
                result = worker.execute(command.argv, str(root/command.cwd), dict(env), command.timeout)
                if not isinstance(result, CommandResult):
                    raise RepoError('Worker returned an invalid command result')
                report['commands'].append({'argv': command.argv, 'cwd': command.cwd,
                                           'exit_code': result.returncode, 'log_tail': result.log[-5000:],
                                           'stop_reason': result.stop_reason})
                if result.returncode == 0 and result.stop_reason is None:
                    break
                recovery = classify_failure(result.log, plan)
                report['recoveries'].append(recovery.to_dict())
                if (result.stop_reason or recovery.action == 'stop' or len(report['recoveries']) > max_recoveries
                        or worker.recover is None or not worker.recover(recovery, env)):
                    report['failure_reason'] = recovery.code if not result.stop_reason else result.stop_reason
                    return report
        if plan.kind == 'web':
            from .web import validate_web_output
            candidates = [p for p in plan.output_dirs if (root/p/'index.html').is_file()]
            if len(candidates) != 1:
                raise RepoError('Missing or ambiguous declared web output directories')
            issues = validate_web_output(root, candidates[0], spa=bool(plan.metadata.get('spa')))
            if issues:
                report['failure_reason'] = 'web-output-validation'
                report['output_issues'] = [asdict(i) for i in issues]
                return report
            report['web_output'] = candidates[0]
            if web_packager is None:
                report['status'] = 'compiled-web-unpackaged'
                return report
            apk = Path(web_packager(root/candidates[0], source))
        elif plan.kind == 'fullstack':
            from .fullstack import https_origin
            origin = https_origin(plan.metadata.get('origin'))
            report.update(status='compiled-fullstack-unhosted',origin=origin,deployment_verified=False)
            if deployment_probe is None:
                return report
            # External reviewed operator callback: verifies an already deployed
            # source commit, actual origin, and a functional backend round trip.
            # This library never starts or publishes arbitrary repository code.
            evidence = deployment_probe(root,source,plan)
            if not isinstance(evidence,dict) or evidence.get('origin')!=origin or evidence.get('commit')!=commit or evidence.get('https_verified') is not True or evidence.get('backend_roundtrip') is not True or not isinstance(evidence.get('evidence_id'),str) or not evidence['evidence_id'].strip():
                report.update(status='deployment-unverified',failure_reason='reviewed deployment evidence missing or mismatched')
                return report
            report.update(status='hosted-unpackaged',deployment_verified=True,deployment_evidence_id=evidence['evidence_id'])
            if hosted_packager is None:return report
            apk = Path(hosted_packager(origin,source))
        else:
            apk = _artifact(root, plan.artifact_globs)
        if not apk.is_file() or apk.is_symlink() or apk.suffix.lower() != '.apk':
            raise RepoError('Worker did not produce a regular APK file')
        report.update(apk_generated=True, status='built-unverified', apk_bytes=apk.stat().st_size,
                      apk_sha256=hashlib.sha256(apk.read_bytes()).hexdigest())
        if apk_inspector is not None:
            inspection = apk_inspector(apk)
            report['inspection'] = inspection
            valid = bool(inspection.get('structurally_valid') and inspection.get('signature', {}).get('verifies')
                         and inspection.get('launchable_activity') and inspection.get('sha256') == report['apk_sha256'])
            report.update(signature_verified=valid, permissions=inspection.get('permissions'),
                          launchable_activity=inspection.get('launchable_activity'),
                          status='verified-apk-runtime-unverified' if valid else 'verification-failed')
            if not valid:
                report['failure_reason'] = 'APK inspection failed structural, signature, activity or digest verification'
        return report
    except (OSError, ValueError) as exc:
        report['failure_reason'] = str(exc)
        return report
    finally:
        report['conversion_seconds'] = round(time.monotonic()-start, 3)
