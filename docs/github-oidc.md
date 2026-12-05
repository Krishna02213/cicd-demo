# GitHub Actions authentication with an IAM role

The pipeline uses GitHub OIDC to assume
`arn:aws:iam::946935221576:role/cicd-demo-github-actions-role`. Each run receives
temporary AWS credentials. It no longer reads `AWS_ACCESS_KEY_ID` or
`AWS_SECRET_ACCESS_KEY` from GitHub Secrets.

## Files

- `.github/workflows/ci.yml`: requests `id-token: write`, assumes the role, logs
  its AWS identity, pushes the image to ECR, and upgrades the website Helm release.
- `github-oidc-trust-policy.json`: trusts GitHub's OIDC provider with audience
  `sts.amazonaws.com` and the repository's immutable subject restricted to `main`.
- `github-actions-permissions.json`: ECR push access restricted to `cicd-demo`,
  registry authentication, and `eks:DescribeCluster` for the target cluster.
- `github-actions-rbac.yaml`: a Role and RoleBinding restricting Kubernetes
  access to the chart resources and Helm release storage in `default`.

These configuration files contain identifiers and policies, not credentials.

## AWS setup used for this repository

The IAM provider is `https://token.actions.githubusercontent.com`. The repository
uses immutable subject claims; its exact allowed subject is:

```text
repo:Krishna02213@204240557/cicd-demo@1481222649:ref:refs/heads/main
```

The role's inline policy is named `cicd-demo-pipeline-permissions`. The EKS
cluster uses `API_AND_CONFIG_MAP` authentication. A STANDARD access entry maps
the role to Kubernetes group `github-actions-deployers`; the saved RBAC binds
that group to the namespaced Helm deployment permissions. No cluster-admin access is required.

Helm manages the application resources; the Deployment still uses rolling updates.
Existing-resource writes are restricted by resource name. CREATE permissions are
limited to the chart resource types in `default`, but cannot be name-restricted
by Kubernetes RBAC. Helm also needs access to Secrets in that namespace for its
dynamically named release records; this includes other Secrets in `default`.
The role cannot manage RBAC, ClusterSecretStores, or resources in other namespaces.
External Secrets Operator and its separate IAM role continue supplying
runtime application secrets; they are independent of GitHub OIDC.

## Validate a run

Push to `main` or manually run the workflow from `main`. In GitHub Actions:

1. `Configure AWS credentials using OIDC` must succeed.
2. `Verify assumed AWS identity` must show an ARN beginning with
   `arn:aws:sts::946935221576:assumed-role/cicd-demo-github-actions-role/`.
3. ECR push and EKS rollout must both succeed.

After a successful migration, the two unused GitHub repository access-key
secrets can be removed. Before deactivating or deleting an IAM user's access
key, check whether anything else uses it. The migration does not require
deleting the IAM user or changing human CLI access.
