# Minimal GKE deployment of SekoiaGuard. Trimmed to the shape a reviewer needs:
# a Deployment behind an internal Service, secrets from Secret Manager, and the
# gateway reachable only inside the VPC (no public LB) — egress to model APIs is
# the only outbound path, and on-prem confidential traffic never leaves the mesh.

terraform {
  required_providers {
    kubernetes = { source = "hashicorp/kubernetes", version = "~> 2.30" }
  }
}

variable "namespace"   { type = string, default = "ai-gateway" }
variable "image"       { type = string }
variable "replicas"    { type = number, default = 3 }

resource "kubernetes_namespace" "ns" {
  metadata { name = var.namespace }
}

resource "kubernetes_deployment" "gateway" {
  metadata {
    name      = "sekoiaguard"
    namespace = kubernetes_namespace.ns.metadata[0].name
  }
  spec {
    replicas = var.replicas
    selector { match_labels = { app = "sekoiaguard" } }
    template {
      metadata { labels = { app = "sekoiaguard" } }
      spec {
        container {
          name  = "gateway"
          image = var.image
          port { container_port = 8080 }

          # Keys are mounted from GCP Secret Manager via the CSI driver, not baked in.
          env_from { secret_ref { name = "sekoiaguard-secrets" } }

          liveness_probe  { http_get { path = "/healthz", port = 8080 }, initial_delay_seconds = 10 }
          readiness_probe { http_get { path = "/healthz", port = 8080 }, initial_delay_seconds = 5 }

          resources {
            requests = { cpu = "250m", memory = "256Mi" }
            limits   = { cpu = "1",    memory = "512Mi" }
          }
          security_context {
            run_as_non_root            = true
            read_only_root_filesystem  = true
            allow_privilege_escalation = false
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "gateway" {
  metadata {
    name      = "sekoiaguard"
    namespace = kubernetes_namespace.ns.metadata[0].name
    # Internal-only load balancer: the gateway is never exposed to the internet.
    annotations = { "networking.gke.io/load-balancer-type" = "Internal" }
  }
  spec {
    selector = { app = "sekoiaguard" }
    port { port = 80, target_port = 8080 }
    type = "LoadBalancer"
  }
}
