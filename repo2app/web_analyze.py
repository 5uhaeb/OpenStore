"""Static analysis of a JavaScript project's package.json. Never executes code.

Decides whether a web project looks like a self-contained static frontend that
a wrapper (Capacitor) can package, or depends on a server/database that a
wrapper cannot provide. Heuristic: results say 'likely', never 'guaranteed'.
"""
from __future__ import annotations

SERVER_DEPS = {
    "express", "fastify", "koa", "hapi", "@hapi/hapi", "@nestjs/core", "restify", "socket.io",
    "mongoose", "mongodb", "pg", "mysql", "mysql2", "sequelize", "typeorm", "@prisma/client",
    "prisma", "better-sqlite3", "sqlite3", "redis", "ioredis", "apollo-server", "nodemailer",
}
SSR_FRAMEWORKS = {"next", "nuxt", "@remix-run/node", "@remix-run/serve", "@sveltejs/kit", "gatsby"}
FRAMEWORKS = [  # (dependency, label, default output dir)
    ("@angular/core", "angular", "dist"),
    ("react-scripts", "react-cra", "build"),
    ("vue", "vue", "dist"),
    ("svelte", "svelte", "dist"),
    ("react", "react", "dist"),
    ("vite", "vite", "dist"),
]


def _deps(pkg):
    out = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        out.update(pkg.get(key) or {})
    return out


def analyze_package(pkg, paths=frozenset()):
    deps, scripts = _deps(pkg), pkg.get("scripts") or {}
    framework, out_dir = "unknown", None
    for dep, label, default_dir in FRAMEWORKS:
        if dep in deps:
            framework, out_dir = label, default_dir
            break
    if "vite" in deps and framework in ("react", "vue", "svelte"):
        framework += "+vite"
    build = "build" if "build" in scripts else None
    reasons = []
    server = sorted(d for d in deps if d in SERVER_DEPS and d in (pkg.get("dependencies") or {}))
    if server:
        reasons.append("server/database dependencies: " + ", ".join(server))
    ssr = sorted(d for d in deps if d in SSR_FRAMEWORKS)
    if ssr:
        reasons.append("server-rendering framework: " + ", ".join(ssr) + " (needs a static-export configuration)")
    start = scripts.get("start", "")
    if any(tok in start for tok in ("node ", "nodemon", "ts-node", "next start", "node server")):
        reasons.append(f"start script runs a server process: {start!r}")
    if not build and "index.html" not in paths:
        reasons.append("no build script and no index.html")
    if server or ssr or start and any(t in start for t in ("node ", "nodemon", "next start", "node server")):
        klass = "server-dependent"
    elif build or "index.html" in paths:
        klass = "static-frontend"
    else:
        klass = "unknown"
    if build is None and "index.html" in paths and klass == "static-frontend":
        out_dir = "."
    lock = next((n for n in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock") if n in paths), None)
    return {"framework": framework, "classification": klass, "build_script": build,
            "output_dir_guess": out_dir, "lockfile": lock, "reasons": reasons,
            "has_capacitor": "@capacitor/core" in deps,
            "note": "Heuristic from package.json only; confirm by building and testing."}
