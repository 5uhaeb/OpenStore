"""Read-only discovery entry point. Planning never executes repository scripts."""
import yaml
from .cross_platform import detect_cross, plan_cross
from .native import detect_native, plan_native
from .web import detect_web, plan_web
from .contracts import BuildPlan, Issue
from .fullstack import plan_fullstack


def detect(root):
    """Ordered candidates, with committed cross-platform targets taking priority."""
    cross = detect_cross(root)
    return tuple(dict.fromkeys((*cross, *(['android-gradle'] if detect_native(root) else []), *detect_web(root))))


def plan(root, framework=None, **options):
    if framework == "node-fullstack":
        return plan_fullstack(root, **options) if "origin" in options else BuildPlan("node-fullstack","fullstack",status="blocked",issues=(Issue("missing-origin","Reviewed HTTPS origin required"),))
    try:
        candidates = detect(root)
    except (OSError, ValueError, TypeError, yaml.YAMLError) as exc:
        return BuildPlan(framework or 'unknown', 'unknown', status='blocked',
                         issues=(Issue('invalid-framework-source', str(exc)),))
    selected = framework or (candidates[0] if candidates else None)
    if selected in detect_cross(root):
        return plan_cross(root, selected)
    if selected == 'android-gradle':
        return plan_native(root, **options)
    if selected in detect_web(root):
        return plan_web(root, selected, **options)
    return BuildPlan(selected or 'unknown', 'unknown', status='unsupported',
                     issues=(Issue('unsupported-framework', 'No supported application framework was detected.'),))
