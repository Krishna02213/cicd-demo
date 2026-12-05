# EKS autoscaling lab

Metrics Server reports CPU and memory usage. HPA adjusts website replicas using CPU
usage relative to the CPU request. Cluster Autoscaler adjusts the managed node
group when pods cannot fit, or when a node can safely be removed.

## Configuration

| Component | Configuration |
| --- | --- |
| Cluster and region | `cicd-demo`, `ap-south-1` |
| Managed node group | `demo-workers`, minimum 2, maximum 3 nodes |
| Metrics Server | Existing EKS-managed deployment, two replicas |
| Website requests per pod | 100m CPU, 32Mi memory |
| Website limits per pod | 500m CPU, 128Mi memory |
| HPA | 2–6 replicas, target average CPU utilization 50% |
| HPA scale-down | 60-second stabilization; remove at most one replica per minute |
| Cluster Autoscaler | Helm chart 9.61.0, app 1.37.0, matching Kubernetes 1.37 |
| Unneeded-node delay | 2 minutes for this lab; other safety checks still apply |

The shorter HPA and node scale-down waits are training settings. Production
workloads should choose stabilization periods based on traffic and availability.
The CPU target is 50% of the 100m request, approximately 50m per website pod.
HPA replica changes do not guarantee node changes: pods must be unschedulable
before node scale-up, and all remaining workloads must fit before node removal.

## Apply the website settings

Website requests, limits, and HPA settings are now managed in
`charts/cicd-demo/values.yaml`. GitHub Actions applies them on each Helm upgrade.
Change those values and push to `main` to deploy them with the next image.
For a chart-only update that preserves the running image, follow
[the Helm deployment guide](helm.md#update-chart-settings-without-changing-the-image).
Do not apply the former standalone HPA manifest or Deployment patches.

## Configure the node group and autoscaler

The files contain resource identifiers and configuration, not AWS credentials.
`cluster-autoscaler-policy.json` restricts scaling writes to the lab's tagged
Auto Scaling group. Update its ARN if the node group is recreated.

```sh
aws eks update-nodegroup-config --cluster-name cicd-demo --nodegroup-name demo-workers --region ap-south-1 --scaling-config minSize=2,maxSize=3
```

The Auto Scaling group needs these tags:

```text
k8s.io/cluster-autoscaler/enabled = true
k8s.io/cluster-autoscaler/cicd-demo = owned
```

The policy and role were created with:

```sh
aws iam create-policy --policy-name cicd-demo-cluster-autoscaler --policy-document file://cluster-autoscaler-policy.json
eksctl create iamserviceaccount --cluster cicd-demo --region ap-south-1 --namespace kube-system --name cluster-autoscaler --role-name cicd-demo-cluster-autoscaler-role --attach-policy-arn arn:aws:iam::946935221576:policy/cicd-demo-cluster-autoscaler --role-only --approve
```

Those creation commands are setup steps; do not rerun them for existing resources.
The cluster's IAM OIDC provider must already be associated. Install or update Helm:

```sh
helm repo add autoscaler https://kubernetes.github.io/autoscaler
helm repo update autoscaler
helm upgrade --install cluster-autoscaler autoscaler/cluster-autoscaler --version 9.61.0 --namespace kube-system --values cluster-autoscaler-values.yaml --wait --timeout 180s
```

## Repeat the load test

The temporary test pod has 32 request loops and a 1500m CPU limit. Its 10-minute
deadline stops traffic automatically, but delete the pod after testing. The earlier
500m generator reached its own CPU limit while website CPU stayed below target.

```sh
kubectl apply -f website-load-test.yaml
kubectl get hpa cicd-demo -n default --watch
```

After observing scale-up, stop watching with Ctrl+C and stop the load:

```sh
kubectl delete pod website-load-test -n default --ignore-not-found
kubectl get hpa cicd-demo -n default --watch
```

Stopping the watch alone does not stop the load. Metrics and stabilization windows
mean scale-down is not instantaneous.

## Node capacity and test procedure

Each current t3.small node advertises 11 pod slots. With all rollout demos restored,
the idle workloads plus Cluster Autoscaler require at least three nodes: fitting
them on two nodes would require 23 slots, while only 22 are available.

For the node scale-down test, temporarily scale the blue-green V1 standby to zero.
V2 remains active; the V1 preview is unavailable during the test. Wait for automatic
node removal, then restore the standby. Restoring it can legitimately trigger node
scale-up again. Do not force the node group's desired count down while pods cannot fit.

```sh
kubectl scale deployment bluegreen-v1 -n rollout-demo --replicas=0
kubectl get nodes --watch
# After automatic scale-down to two nodes:
kubectl scale deployment bluegreen-v1 -n rollout-demo --replicas=1
kubectl rollout status deployment/bluegreen-v1 -n rollout-demo --timeout=300s
```

Inspect status and decisions with:

```sh
kubectl top nodes
kubectl top pods -n default
kubectl describe hpa cicd-demo -n default
kubectl get configmap cluster-autoscaler-status -n kube-system -o jsonpath='{.data.status}'
kubectl logs deployment/cluster-autoscaler -n kube-system --tail=100
```

Test results and final state are recorded in `autoscaling-validation.txt` beside
this document. The recorded initial scale-up and HPA events are retained from the
live cluster's Kubernetes event history.
