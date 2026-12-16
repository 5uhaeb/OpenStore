"""Explicit packaging command for an already-built static web directory."""
import argparse
import json
from .static_web import package_static

def main():
    p=argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--name", required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--license", required=True)
    p.add_argument("--authorized",action="store_true")
    a=p.parse_args()
    if not a.authorized:
        p.error("Confirm rights and review source before packaging.")
    print(json.dumps(package_static(a.source,a.output,a.name,a.repo,a.commit,a.license),indent=2))

if __name__=="__main__":
    main()
