# Lab 11: Deployment Guide

## Prerequisites

- Azure CLI authenticated (`az login`)
- Terraform >= 1.7 installed
- A running Azure Container Apps Environment, shared with the other labs
  (`cae-ai-ml-production-labs-dev`), created once via `infra/azure/bootstrap`
- A GHCR package `finetune-project-classifier` visible to the Container App
  Environment at pull time. The Terraform here has no `registry`/`secret`
  block, so the image must be **public** on GHCR, or a registry block with a
  GHCR PAT (matching the pattern in lab 01/05/10's `infra/main.tf`) needs
  adding before deploying a private package.

## Build and push the image

```bash
cd ai-ml-production-labs   # repo root; the Dockerfile build context is the whole workspace

docker build -f labs/11-finetune-project-classifier/Dockerfile \
  -t ghcr.io/<github-username>/finetune-project-classifier:latest .

echo "$GHCR_PAT" | docker login ghcr.io -u <github-username> --password-stdin
docker push ghcr.io/<github-username>/finetune-project-classifier:latest
```

The image trains the bundled sample dataset during `docker build`, so the
pushed image already serves a model on first request. There is no CI job that
builds and pushes this image automatically yet; `docker-build.yml` validates
the build only, and neither `deploy-azure-container-app.yml` nor
`integration-test.yml` lists lab 11 among their deployable labs. Wiring that
in is future work, not part of this change.

## Deploy

```bash
cd labs/11-finetune-project-classifier/infra

cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars: container_image should point at the tag just pushed

terraform init
terraform plan
terraform apply
```

Terraform outputs the Container App FQDN on success:

```
Outputs:
fqdn = "ca-finetune-project-classifier-dev.<region>.azurecontainerapps.io"
```

## Health checks and restart behavior

`template.container` declares a `liveness_probe` against `/health` and a
`readiness_probe` against `/ready`, both HTTP on port 8000:

- `/health` returns 200 as soon as the process is up; it does not depend on
  the model being loaded.
- `/ready` returns 200 only once the model has loaded successfully, 503
  otherwise. The `liveness_probe` carries a 10 second `initial_delay` so the
  first model load is not mistaken for a liveness failure.

Container Apps restarts a replica automatically when its liveness probe fails
past `failure_count_threshold` (provider default: 3 consecutive failures).
There is no separate restart-policy resource or attribute in the `azurerm`
provider for Container Apps; this auto-restart is a platform behavior that
comes from declaring the probe, not from extra Terraform configuration.

## Resource limits

`cpu = 0.5` and `memory = "1Gi"` on the container size the replica directly.
Azure Container Apps has no separate Kubernetes-style `resources.limits`
block: the `cpu`/`memory` pair on `template.container` is both the request
and the ceiling for that container.

## Verify

```bash
export BASE_URL="https://$(terraform output -raw fqdn)"

curl "$BASE_URL/health"
curl "$BASE_URL/ready"
curl -X POST "$BASE_URL/predict" \
  -H "Content-Type: application/json" \
  -d '{"description":"A FastAPI service with OpenAPI and health checks"}'
```

This step needs a real Azure subscription and has not been run from this
change; the routes above are exercised locally in
`labs/11-finetune-project-classifier/tests/test_app.py` and in the compose
workflow described in the lab's `README.md`.

## Teardown

```bash
cd labs/11-finetune-project-classifier/infra
terraform destroy
```

On networks where the `listSecrets`/`listKeys` call is blocked (see the
repo's Azure/Terraform notes), add `-refresh=false`:

```bash
terraform destroy -refresh=false -auto-approve
```

## Variables

| Variable | Set via | Default |
|---|---|---|
| `resource_group_name` | `terraform.tfvars` | `rg-ai-ml-production-labs-dev` |
| `location` | `terraform.tfvars` | `eastus` |
| `container_app_name` | `terraform.tfvars` | `ca-finetune-project-classifier-dev` |
| `container_image` | `terraform.tfvars` | (required, no default) |
| `environment_name` | `terraform.tfvars` | `cae-ai-ml-production-labs-dev` |
