"""Operator-only Android build entrypoint; runs only on a dedicated isolated host."""
import argparse
import json
from .core import inspect
from .android_pipeline import build_android

def main():
    p=argparse.ArgumentParser()
    p.add_argument("repository")
    p.add_argument("--commit",required=True)
    p.add_argument("--module")
    p.add_argument("--workdir",required=True)
    p.add_argument("--build-tools",required=True)
    p.add_argument("--image",required=True)
    p.add_argument("--authorized",action="store_true")
    a=p.parse_args()
    if not a.authorized:p.error("Explicit dedicated isolated-host authorization required")
    record=inspect(a.repository)
    if record["commit"]!=a.commit:p.error("Repository HEAD does not match authorized commit")
    print(json.dumps(build_android(record,a.workdir,a.build_tools,a.image,a.module,True),indent=2))
if __name__=="__main__":main()
