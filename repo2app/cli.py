"""Run with python -m repo2app.cli inspect|build https://github.com/owner/repo."""
import argparse
import json
import sys

from .core import RepoError, inspect, build_plan
from .worker import build_in_container


def main(argv=None):
    p = argparse.ArgumentParser(description="OpenStore Repo2App alpha")
    p.add_argument("command", choices=["inspect", "plan", "build"])
    p.add_argument("repository", help="HTTPS GitHub repository URL")
    p.add_argument("--module")
    p.add_argument("--image", default="openstore-android-builder:local")
    p.add_argument("--out", default="./dist")
    p.add_argument("--i-understand-untrusted-code", action="store_true")
    args = p.parse_args(argv)
    try:
        data = inspect(args.repository)
        if args.command == "plan":
            data = build_plan(data, args.module)
        elif args.command == "build":
            data = build_in_container(
                data, args.out, args.image, args.module,
                consent=args.i_understand_untrusted_code)
        print(json.dumps(data, indent=2))
        return 0 if data.get("status") != "failed" else 1
    except RepoError as exc:
        print("Repo2App:", exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
