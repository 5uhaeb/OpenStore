"""Data-only adapter interface; source commands require a separate reviewed worker."""
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Command:
    argv: tuple[str, ...]
    cwd: str = '.'
    timeout: int = 600


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    recoverable: bool = False


@dataclass(frozen=True)
class BuildPlan:
    framework: str
    kind: str
    status: str = 'ready'
    commands: tuple[Command, ...] = ()
    output_dirs: tuple[str, ...] = ()
    artifact_globs: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    requirements: dict = field(default_factory=dict)
    issues: tuple[Issue, ...] = ()
    metadata: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)
