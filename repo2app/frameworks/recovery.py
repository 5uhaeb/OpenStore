"""Bounded recovery descriptions. Never rewrite application/dependency versions."""
import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Recovery:
    code: str
    message: str
    action: str = 'stop'
    arguments: tuple = ()
    changes_source: bool = False

    def to_dict(self):
        return asdict(self)


def classify_failure(log, plan):
    text = str(log)[-64000:]
    if re.search(r'ERESOLVE|unable to resolve dependency tree|conflicting peer dependency|version solving failed', text, re.I):
        return Recovery('dependency-conflict', 'Dependency conflicts require reviewed lockfile changes; no force or legacy-peer-deps retry.')
    if re.search(r'ERR_PNPM_OUTDATED_LOCKFILE|frozen.lockfile|lockfile.*not.*up.to.date|package-lock.*sync', text, re.I):
        return Recovery('lockfile-mismatch', 'Update and review the lockfile with its declared package manager.')
    if re.search(r'EBADENGINE|unsupported.*(node|flutter|gradle)|node.js version.*not supported', text, re.I):
        return Recovery('unsupported-tool-version', 'Install the declared compatible toolchain; do not patch engine requirements.')
    sdk = re.search(r"(?:failed to find|not installed|missing).*?(?:platforms;android-|android-)(\d{2,3})", text, re.I)
    if sdk:
        expected = plan.requirements.get('compile_sdk')
        version = int(sdk.group(1))
        if expected == version:
            return Recovery('missing-sdk', 'Install only the declared Android SDK platform on an authorized worker with accepted licenses.', 'install-sdk', ('platforms;android-'+str(version),))
        return Recovery('sdk-review-required', 'The failing SDK differs from static requirements; inspect the build configuration.')
    if ('JdkImageTransform' in text and 'jmod' in text and 'Cgroup' in text and '--module-version' in text):
        return Recovery('jdk-container-version-output', 'JVM container diagnostics contaminated jmod version input. Retry only on an operator-approved resource-bounded worker.', 'clean-jvm-version', ('-XX:-UseContainerSupport',))
    if re.search(r'Android Gradle plugin requires Java|Unsupported class file major version|Could not determine java version|JAVA_HOME.*invalid', text, re.I):
        return Recovery('jdk-incompatible', 'Select an already installed compatible JDK from the detected requirement range.', 'select-jdk', (plan.requirements.get('min_jdk'), plan.requirements.get('max_java')))
    if re.search(r'license.*not accepted|licenses have not been accepted', text, re.I):
        return Recovery('sdk-license-required', 'Operator acceptance is required; automatic license bypass is forbidden.')
    if re.search(r'ANDROID_HOME|SDK location not found', text, re.I):
        return Recovery('missing-sdk-environment', 'Configure the worker Android SDK path.', 'configure-sdk')
    if re.search(r'ENOENT.*(?:dist|build|www)|webDir.*does not exist|output.*directory.*not found', text, re.I):
        return Recovery('missing-output', 'Search only the output directories declared by the adapter.', 'locate-output', tuple(plan.output_dirs))
    if re.search(r'missing.*(?:environment|api.key)|environment variable.*(?:missing|required)|not defined.*VITE_', text, re.I):
        return Recovery('application-config-required', 'Application environment values require operator configuration; no fake defaults.')
    return Recovery('build-failed', 'No deterministic recovery is known. Preserve logs and inspect this configuration.')
