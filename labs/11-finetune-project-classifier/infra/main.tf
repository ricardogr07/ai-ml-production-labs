terraform {
  required_version = ">= 1.7"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.3"
    }
  }
}

provider "azurerm" {
  features {}
  skip_provider_registration = true
}

variable "resource_group_name" {
  type = string
}

variable "location" {
  type = string
}

variable "container_app_name" {
  type = string
}

variable "container_image" {
  type = string
}

variable "environment_name" {
  type = string
}

# The environment is shared across labs and created outside this config, so it
# is read, never managed here. A destroy of this lab must not take the
# environment (and every other lab's app) with it.
data "azurerm_container_app_environment" "this" {
  name                = var.environment_name
  resource_group_name = var.resource_group_name
}

resource "azurerm_container_app" "this" {
  name                         = var.container_app_name
  container_app_environment_id = data.azurerm_container_app_environment.this.id
  resource_group_name          = var.resource_group_name
  revision_mode                = "Single"

  ingress {
    external_enabled = true
    target_port      = 8000
    transport        = "auto"
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    container {
      name  = var.container_app_name
      image = var.container_image
      # Resource limits: Container Apps sizes a container by cpu/memory
      # directly, there is no separate limits block as in Kubernetes.
      cpu    = 0.5
      memory = "1Gi"

      # The model loads lazily on first /ready check, so a generous initial
      # delay avoids counting the model load itself as a failed probe.
      liveness_probe {
        transport     = "HTTP"
        port          = 8000
        path          = "/health"
        initial_delay = 10
      }

      readiness_probe {
        transport = "HTTP"
        port      = 8000
        path      = "/ready"
      }
    }

    # Scale to zero: the lab costs nothing between demos, at the price of a
    # cold start on the first request after idle.
    min_replicas = 0
    max_replicas = 2
  }
}

output "fqdn" {
  value = azurerm_container_app.this.ingress[0].fqdn
}
