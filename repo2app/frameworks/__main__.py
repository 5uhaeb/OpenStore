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
    args = parser.parse_args()
    result = plan(args.source, args.framework, origin=args.origin, start_script=args.start_script, build_script=args.build_script) if args.framework == "node-fullstack" else plan(args.source, args.framework)
    print(json.dumps(result.to_dict(), indent=2))
    return 0 if result.status == 'ready' else 2


if __name__ == '__main__':
    raise SystemExit(main())
