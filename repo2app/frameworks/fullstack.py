"""Read-only Node full-stack conversion contract; source execution is separate."""
import re
from pathlib import Path
from urllib.parse import urlsplit
from .web import package_manager_plan, _json, _root, _relative, _path
from .contracts import BuildPlan, Command, Issue

def https_origin(value):
    if not isinstance(value,str) or any(c.isspace() for c in value):raise ValueError("HTTPS origin required")
    u=urlsplit(value)
    if u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None or u.port not in (None,443) or u.path not in ("","/") or u.query or u.fragment or not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?",u.hostname) or "." not in u.hostname:raise ValueError("HTTPS origin required")
    return "https://"+u.hostname.lower()

def plan_fullstack(root, origin, *, start_script="start", build_script=None, env_names=()):
    try:
        root=_root(root);origin=https_origin(origin);pkg=_json(root,"package.json")
        scripts=pkg.get("scripts",{})
        if not isinstance(scripts,dict):raise ValueError("Invalid scripts")
        if not re.fullmatch(r"[a-zA-Z0-9:_-]{1,64}",start_script) or not isinstance(scripts.get(start_script),str) or not scripts[start_script].strip():raise ValueError("Explicit committed server start script required")
        if build_script is not None and (not re.fullmatch(r"[a-zA-Z0-9:_-]{1,64}",build_script) or not isinstance(scripts.get(build_script),str) or not scripts[build_script].strip()):raise ValueError("Explicit committed build script required")
        if any(not isinstance(x,str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,100}",x) for x in env_names):raise ValueError("Only environment variable names")
        manager,install,meta,issues=package_manager_plan(root)
        if manager not in ("npm","pnpm","yarn","bun"):raise ValueError("Supported locked manager required")
        commands=install+((Command((manager,"run",build_script)),) if build_script else ())
        return BuildPlan("node-fullstack","fullstack",status="blocked" if issues else "ready",commands=commands,tools=("node",manager),issues=issues,requirements={"environment_names":sorted(set(env_names))},metadata={**meta,"start_argv":[manager,"run",start_script],"origin":origin,"source_configuration_modified":False,"deployment_verified":False,"frontend_backend_same_origin":True,"verification":"plan-only","backend_required":True})
    except (ValueError,TypeError,OSError,AttributeError) as e:
        return BuildPlan("node-fullstack","fullstack",status="blocked",issues=(Issue("invalid-fullstack-plan",str(e)),))
