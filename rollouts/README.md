# Canary and blue-green rollout demonstrations

These demonstrations run in the existing `cicd-demo` EKS cluster. The original website continues to run at `/` with its existing GitHub Actions rolling-update workflow.

## Open the demonstrations

- Canary: http://k8s-default-cicddemo-138c4a6baa-329987203.ap-south-1.elb.amazonaws.com/canary/
- Blue-green active release: http://k8s-default-cicddemo-138c4a6baa-329987203.ap-south-1.elb.amazonaws.com/bluegreen/
- Blue-green standby preview: http://k8s-default-cicddemo-138c4a6baa-329987203.ap-south-1.elb.amazonaws.com/bluegreen-preview/

V1 is blue; V2 is green. Each image also exposes `/version` returning JSON. The demo responses disable caching so requests reveal the version that actually served them. A small number of browser refreshes will not produce an exact percentage.

## What was installed

Istio 1.32.1 supplies an `istiod` control plane and a single `rollout-gateway` in the `default` namespace. The gateway is a ClusterIP service behind the existing ALB. The ALB's three demo paths forward traffic to this gateway. Four small deployments live in the sidecar-enabled `rollout-demo` namespace:

- `canary-v1` and `canary-v2` share the `canary` service. Their `version` labels define the two Istio DestinationRule subsets.
- `bluegreen-v1` and `bluegreen-v2` remain running together. The `bluegreen-active` service selector chooses the live version; `bluegreen-preview` chooses the standby.

No new EC2 nodes or AWS load balancers were provisioned. These pods consume existing node capacity, and the two additional images occupy ECR storage.

## Canary: move traffic gradually

Istio's `VirtualService` sets request weights independently of pod counts. A 90/10 configuration gives V1 approximately 90% of requests and V2 approximately 10%. If readiness and request checks pass, an operator can increase the V2 share. If checks fail, send 100% back to V1.

From the project directory:

```sh
python3 rollouts/control.py canary 10   # 90% V1, 10% V2
python3 rollouts/control.py canary 50   # 50% V1, 50% V2
python3 rollouts/control.py canary 100  # promote V2
python3 rollouts/control.py canary 0    # roll back to V1
python3 rollouts/control.py sample canary --requests 300
```

Changes take a few seconds to reach the proxy. Each request is independently routed, so observed totals vary around the configured weights.

## Blue-green: switch the active release

Both versions run with equal replica counts. Preview the standby, then change which version the active service selects. Keep the previous version ready so that a second selector change can roll back. Endpoint and proxy configuration take a few seconds to converge; requests already in flight can finish on the previous version.

```sh
python3 rollouts/control.py bluegreen green  # activate V2, preview V1
python3 rollouts/control.py bluegreen blue   # roll back to V1, preview V2
python3 rollouts/control.py sample bluegreen --requests 100
python3 rollouts/control.py sample bluegreen-preview --requests 100
```

## Test evidence and final state

`test-results.json` contains the measured public-ALB request counts and timestamps, including:

- Canary: V1 baseline, 10% V2, 50% V2, full V2 promotion, and full V1 rollback.
- Blue-green: V1 baseline, V2 standby preview, full V2 promotion, V1 standby preview, and V1 rollback.
- Final demonstration state: canary 90/10, blue-green active V2, and preview V1. Both old and new deployments remain ready.

Repeat the complete experiment with:

```sh
python3 rollouts/verify.py
```

This changes demo routes while testing. It checks response versions and HTTP success after each configuration converges. Weighted splits allow statistical variation; 0% and 100% stages require exact results. This is a functional traffic-routing demonstration, not a production load test or automated metrics-based release gate. The existing GitHub Actions workflow still deploys the main website using rolling updates; these demo promotions are controlled by the commands above.

## Files

| File | Purpose |
| --- | --- |
| `istio.yaml` | Istio installation profile with small resource requests and a ClusterIP gateway. |
| `image/Dockerfile`, `image/nginx.conf`, `image/v1/`, `image/v2/` | Build the two visibly different releases and their health/version endpoints. |
| `images.json` | Exact ECR image tags used in the demonstration. |
| `namespace.yaml` | Separate namespace with Istio sidecar injection enabled. |
| `workloads.yaml` | Four deployments and canary/active/preview services. |
| `routing.yaml` | Istio Gateway, version subsets, weighted canary route, and blue-green routes. |
| `control.py` | Commands to adjust traffic, switch active versions, and measure responses. |
| `verify.py`, `test-results.json` | Repeatable experiment and recorded results. |
| `../charts/cicd-demo/templates/ingress.yaml` | Existing ALB ingress with the additional demo paths and domain annotation. |

## Reapply the existing demo configuration

Istio must be installed first. The official Istio 1.32.1 distribution was checksum-verified and used with:

```sh
istioctl install -f rollouts/istio.yaml -y
kubectl apply -f rollouts/namespace.yaml
kubectl apply -f rollouts/workloads.yaml
kubectl apply -f rollouts/routing.yaml
# Ingress routes are managed by the cicd-demo Helm release; see docs/helm.md.
```

The saved manifests restore the final demonstration state. `verify.py` tests baseline, promotion, and rollback before restoring that state too.

## References

- [Istio traffic shifting](https://istio.io/latest/docs/tasks/traffic-management/traffic-shifting/)
- [Istio supported Kubernetes versions](https://istio.io/latest/docs/releases/supported-releases/)
- [Kubernetes Services and selectors](https://kubernetes.io/docs/concepts/services-networking/service/)
