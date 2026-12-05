# cicd-demo chart

Packages the website Deployment, Service, HPA, ALB Ingress, and ExternalSecret.
Configuration lives in `values.yaml`; prerequisites and deployment instructions
are in [the Helm guide](../../docs/helm.md).

```sh
helm lint ./charts/cicd-demo
helm template cicd-demo ./charts/cicd-demo --namespace default
```

The chart uses the existing resource names and expects the shared
`aws-secretsmanager` ClusterSecretStore and controllers to exist. CI supplies the
image tag for every release. Keep this app in the `default` namespace to use the
existing Service, Ingress backends, and pipeline RBAC.
