# Launchpad — CI/CD Demo

A small responsive website with three interactive color palettes. Built with plain HTML, CSS, and JavaScript and served by an unprivileged Nginx container.

## Run locally

```sh
docker build -t cicd-demo:local .
docker run --rm -p 8080:8080 cicd-demo:local
```

Open http://localhost:8080. The health endpoint is `/healthz`.

## Deployment target

- AWS region: `ap-south-1` (Mumbai)
- ECR repository: `cicd-demo`
- Pipeline: GitHub Actions → Docker build → ECR push → Helm upgrade → EKS deployment
- Container and Kubernetes service target port: `8080`

The CI/CD workflow builds images, pushes them to ECR, and deploys the application through the Helm chart in `charts/cicd-demo/`. See [Helm deployment](docs/helm.md) for configuration, upgrades, verification, and rollback. The cluster also has tested [canary and blue-green demonstrations](rollouts/README.md), with repeatable promotion and rollback commands. No AWS credentials belong in this repository.

## Pipeline diagram and website access

Open [docs/pipeline-diagram.html](docs/pipeline-diagram.html) locally in a browser for a simple visual overview, with expandable file explanations.

`charts/cicd-demo/templates/ingress.yaml` routes the website and rollout demo paths through the existing AWS load balancer. `iam_policy.json` provides the AWS permissions used by the Load Balancer Controller. `external-dns-values.yaml` configures ExternalDNS to update the Cloudflare domain from the ingress address; its API token is supplied through a Kubernetes secret and is not stored here. The domain currently uses DNS-only mode; HTTPS setup is pending.

## Try a new release

For Metrics Server, HPA, Cluster Autoscaler, load testing, and node capacity details,
see [the autoscaling lab](docs/autoscaling.md).

Edit the headline in `index.html`, update the release labels, commit, and push to `main`. GitHub Actions builds and deploys the new image; the changed page helps verify that the deployment reached the cluster.
