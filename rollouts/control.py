#!/usr/bin/env python3
"""Change the live demo routes, or count responses from the real load balancer."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
from urllib.request import Request, urlopen

CONTEXT = "user1@cicd-demo.ap-south-1.eksctl.io"
NAMESPACE = "rollout-demo"

def kubectl(*args):
    return subprocess.run(["kubectl", "--context", CONTEXT, *args], check=True, capture_output=True, text=True).stdout

def canary(percent):
    patch = [
        {"op": "replace", "path": "/spec/http/0/route/0/weight", "value": 100 - percent},
        {"op": "replace", "path": "/spec/http/0/route/1/weight", "value": percent},
    ]
    kubectl("patch", "virtualservice", "canary-routing", "-n", NAMESPACE, "--type=json", "-p", json.dumps(patch))
    print(f"Canary: V1 {100-percent}%, V2 {percent}%. Allow a few seconds for proxy configuration to converge.")

def bluegreen(color):
    active, preview = ("v1", "v2") if color == "blue" else ("v2", "v1")
    for name, version in [("bluegreen-active", active), ("bluegreen-preview", preview)]:
        patch = {"spec": {"selector": {"app": "bluegreen", "version": version}}}
        kubectl("patch", "service", name, "-n", NAMESPACE, "--type=merge", "-p", json.dumps(patch))
    print(f"Blue-green: {color} ({active}) is active; {preview} remains available for preview and rollback.")

def sample(route, count):
    ingress = json.loads(kubectl("get", "ingress", "cicd-demo-ingress", "-n", "default", "-o", "json"))
    host = ingress["status"]["loadBalancer"]["ingress"][0]["hostname"]
    url = f"http://{host}/{route}/version"
    def fetch(_):
        try:
            with urlopen(Request(url, headers={"Cache-Control": "no-cache", "Connection": "close"}), timeout=15) as response:
                version = json.load(response)["version"]
                return version if version in ("v1", "v2") else "unexpected-version"
        except Exception as error:
            return "error:" + type(error).__name__
    with ThreadPoolExecutor(max_workers=8) as pool:
        counts = Counter(pool.map(fetch, range(count)))
    result = {"route": route, "requests": count, "counts": dict(counts),
              "v2Percent": round(100 * counts.get("v2", 0) / count, 2)}
    print(json.dumps(result, indent=2))
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    canary_parser = actions.add_parser("canary")
    canary_parser.add_argument("v2_percent", type=int, choices=range(101), metavar="0..100")
    bluegreen_parser = actions.add_parser("bluegreen")
    bluegreen_parser.add_argument("color", choices=("blue", "green"))
    sample_parser = actions.add_parser("sample")
    sample_parser.add_argument("route", choices=("canary", "bluegreen", "bluegreen-preview"))
    sample_parser.add_argument("--requests", type=int, default=300)
    args = parser.parse_args()
    if args.action == "canary": canary(args.v2_percent)
    elif args.action == "bluegreen": bluegreen(args.color)
    else:
        if not 1 <= args.requests <= 2000: parser.error("Use between 1 and 2000 requests.")
        result = sample(args.route, args.requests)
        if any(key not in ("v1", "v2") for key in result["counts"]): raise SystemExit(1)
