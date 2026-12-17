"""Print a build plan; deliberately does not offer implicit host execution."""
import argparse
import json
from .api import plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('--framework')
    parser.add_argument('--origin')
    parser.add_argument('--start-script', default='start')
    parser.add_argument('--build-script')
    parser.add_argument('--discover-adapters', action='store_true')
    args = parser.parse_args()
    if args.discover_adapters:
        from ..adapter_discovery import discover
        print(json.dumps(discover(args.source),indent=2))
        return 0
    result = plan(args.source, args.framework, origin=args.origin, start_script=args.start_script, build_script=args.build_script) if args.framework == "node-fullstack" else plan(args.source, args.framework)
    print(json.dumps(result.to_dict(), indent=2))
    return 0 if result.status == 'ready' else 2


if __name__ == '__main__':
    raise SystemExit(main())
