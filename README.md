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
- Planned pipeline: GitHub Actions → Docker build → ECR push → EKS deployment
- Container and Kubernetes service target port: `8080`

The CI/CD workflow and EKS deployment will be configured in the next steps. No AWS credentials belong in this repository.

## Try a new release

Edit the headline in `index.html`, update the release labels, commit, and push. After the pipeline is configured, the changed page will help verify that a new deployment reached the cluster.
