# Helm deployment

The website is managed as Helm release `cicd-demo` in namespace `default` on
EKS cluster `cicd-demo` in `ap-south-1`. Use Helm 4.3.2, matching CI.

## What the chart owns

| Template | Existing resource |
| --- | --- |
| `deployment.yaml` | Deployment `cicd-demo` |
| `service.yaml` | Service `cicd-demo-service`, port 80 to container port 8080 |
| `hpa.yaml` | HPA `cicd-demo`, 2–6 replicas, 50% CPU target |
| `ingress.yaml` | Ingress `cicd-demo-ingress`, website and rollout demo routes |
| `external-secret.yaml` | ExternalSecret `website-secret` |

`Chart.yaml` describes the package. `values.yaml` contains the image, ports,
resource requests/limits, rolling-update settings, HPA, secret references, and
Ingress configuration. `templates/` turns those values into Kubernetes resources.
The chart retains the existing resource names and is intended for one installation
per namespace. While the HPA is enabled, the Deployment omits `spec.replicas` so
Helm upgrades do not reset the HPA's replica count.

The shared `ClusterSecretStore` stays outside the app chart in
`cluster-secret-store.yaml`. External Secrets Operator, ExternalDNS, the load
balancer controller, Metrics Server, Cluster Autoscaler, and the separate Istio
rollout demos retain their existing management. The operator, rather than Helm,
owns the generated `website-secret` Kubernetes Secret. Secret values remain in
AWS Secrets Manager. An environment-variable secret change still requires a pod
restart to be visible to the application.

## Validate locally

```sh
helm lint ./charts/cicd-demo
helm template cicd-demo ./charts/cicd-demo --namespace default
```

## Normal pipeline deployment

Push changes to `main`. GitHub Actions validates the chart, assumes the existing
AWS role through GitHub OIDC, builds and pushes the image, and runs:

```sh
helm upgrade --install cicd-demo ./charts/cicd-demo \
  --namespace default \
  --set-string image.repository="$ECR_REGISTRY/$ECR_REPOSITORY" \
  --set-string image.tag="$IMAGE_TAG" \
  --server-side=false \
  --wait=legacy \
  --rollback-on-failure \
  --timeout 300s \
  --history-max 10
```

CI sets the unique image tag to `GITHUB_SHA-GITHUB_RUN_ID-GITHUB_RUN_ATTEMPT`.
It verifies the Deployment rollout and ExternalSecret readiness afterwards.
`--server-side=false` consistently uses client-side patches for the resources
migrated from kubectl. The legacy readiness strategy avoids Helm 4 watcher
permissions for unrelated resource kinds. Failed upgrades roll back to the
previous successful Helm revision; the first install has no previous revision.
CI deployments are serialized to avoid overlapping Helm operations.

## Update chart settings without changing the image

Edit `values.yaml`, then retain the currently deployed image when upgrading locally:

```sh
CURRENT_IMAGE=$(kubectl get deployment cicd-demo -n default -o jsonpath='{.spec.template.spec.containers[?(@.name=="cicd-demo")].image}')
helm upgrade cicd-demo ./charts/cicd-demo \
  --namespace default \
  --set-string image.repository="${CURRENT_IMAGE%:*}" \
  --set-string image.tag="${CURRENT_IMAGE##*:}" \
  --server-side=false --wait=legacy --rollback-on-failure --timeout 300s
```

The image in the default values records the migration baseline; CI always overrides
it. Applying the default values alone after later releases would restore that old
image, so use the command above for chart-only local changes.

## Inspect and roll back

```sh
helm status cicd-demo -n default
helm history cicd-demo -n default
kubectl get deployment,service,hpa,ingress -n default
kubectl get externalsecret website-secret -n default
curl --fail http://krishnasenportfolio.win/healthz
```

To restore a previous revision, inspect history and choose the desired number:

```sh
helm rollback cicd-demo REVISION -n default --wait=legacy --timeout 300s
```

A Helm rollback restores the chart and its saved values; it does not roll back
the value stored in AWS Secrets Manager.

## One-time migration

The five existing resources were checked for Helm ownership and backed up outside
the repository before adoption. The initial deployment used `--take-ownership`
with the currently running image. Routine CI upgrades deliberately omit this flag
so they do not silently take resources from another release. Do not uninstall the
release to migrate it: uninstalling deletes resources managed by the release.

The former `ingress.yaml`, `website-hpa.yaml`, Deployment patch files, and combined
`external-secrets.yaml` were replaced by the chart and `cluster-secret-store.yaml`.
The load-test manifest and cluster-level configuration remain separate.

## Pipeline permissions

Apply `github-actions-rbac.yaml` as a cluster administrator when bootstrapping or
changing pipeline permissions. The workflow cannot grant itself permissions.
The Role is confined to `default`; writes to existing chart resources are
restricted to their names. CREATE requests cannot be name-restricted by Kubernetes
RBAC. Helm's dynamically named release Secrets require namespace-wide Secret
permissions, including access to other Secrets in that namespace. Pod and
ReplicaSet access is read-only for readiness checks. No IAM policy, OIDC trust,
cluster-wide RBAC, or IAM user key changes are required for this migration.

References: [Helm upgrade](https://helm.sh/docs/helm/helm_upgrade/) and
[Helm RBAC](https://helm.sh/docs/topics/rbac/).
