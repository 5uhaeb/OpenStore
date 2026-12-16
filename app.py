"""Local-only OpenStore API: never executes third-party code."""
import os
from flask import Flask, jsonify, render_template, request

from repo2app.core import RepoError, build_plan, inspect, search_repositories

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096


@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; "
        "script-src 'self'; style-src 'self'; connect-src 'self'")
    return response


@app.route("/")
def home():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "service": "OpenStore Repo2App", "version": "0.1.0"})


@app.get("/api/search")
def search():
    try:
        return jsonify({"results": search_repositories(request.args.get("q", ""))})
    except RepoError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "GitHub search unavailable."}), 502


@app.post("/api/inspect")
def repo_inspect():
    try:
        data = request.get_json(silent=True) or {}
        return jsonify(inspect(data.get("url", "")))
    except RepoError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "GitHub inspection unavailable."}), 502


@app.post("/api/plan")
def plan():
    try:
        data = request.get_json(silent=True) or {}
        record = inspect(data.get("url", ""))
        return jsonify(build_plan(record, data.get("module")))
    except RepoError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "Build planning unavailable."}), 502


if __name__ == "__main__":
    # Deliberate loopback binding: no auth, quotas or public build endpoint.
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8080")), debug=False)
