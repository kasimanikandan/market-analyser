###############################################################################
# Market Analyser — GCP managed infrastructure (shared by Cloud Run & GKE).
#
# Provisions: Artifact Registry, Secret Manager, Cloud SQL (Postgres),
# Memorystore (Redis), GCS, networking (VPC + PSC), Cloud Armor, service
# accounts, and (optionally) a GKE Autopilot cluster.
#
# Usage:
#   terraform init
#   terraform apply -var project_id=my-proj -var region=us-central1 \
#                   -var deployment_target=cloudrun   # or "gke"
###############################################################################

terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# ── Enable required APIs ─────────────────────────────────────────────────────
resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",
    "container.googleapis.com",
    "sqladmin.googleapis.com",
    "redis.googleapis.com",
    "secretmanager.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "cloudscheduler.googleapis.com",
    "cloudtasks.googleapis.com",
    "servicenetworking.googleapis.com",
    "vpcaccess.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

# ── Networking: private VPC + PSC for managed services ───────────────────────
resource "google_compute_network" "vpc" {
  name                    = "market-analyser-vpc"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.apis]
}

resource "google_compute_subnetwork" "subnet" {
  name          = "run-subnet"
  ip_cidr_range = "10.10.0.0/20"
  region        = var.region
  network       = google_compute_network.vpc.id
}

resource "google_compute_global_address" "private_ip" {
  name          = "private-services-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.vpc.id
}

resource "google_service_networking_connection" "psc" {
  network                 = google_compute_network.vpc.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip.name]
}

# ── Artifact Registry ────────────────────────────────────────────────────────
resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "market-analyser"
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

# ── Cloud SQL (PostgreSQL 16) — private IP, HA ───────────────────────────────
resource "google_sql_database_instance" "postgres" {
  name             = "market-analyser-pg"
  database_version = "POSTGRES_16"
  region           = var.region
  depends_on       = [google_service_networking_connection.psc]

  settings {
    tier              = var.sql_tier
    availability_type = "REGIONAL" # HA
    disk_autoresize   = true
    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.vpc.id
    }
  }
  deletion_protection = true
}

resource "google_sql_database" "app_db" {
  name     = "marketanalyser"
  instance = google_sql_database_instance.postgres.name
}

resource "google_sql_user" "app_user" {
  name     = "marketanalyser"
  instance = google_sql_database_instance.postgres.name
  password = var.db_password
}

# ── Memorystore (Redis) — HA tier ────────────────────────────────────────────
resource "google_redis_instance" "cache" {
  name               = "market-analyser-redis"
  tier               = "STANDARD_HA"
  memory_size_gb     = var.redis_memory_gb
  region             = var.region
  authorized_network = google_compute_network.vpc.id
  redis_version      = "REDIS_7_2"
  depends_on         = [google_project_service.apis]
}

# ── Cloud Storage (reports, exports) ─────────────────────────────────────────
resource "google_storage_bucket" "reports" {
  name                        = "${var.project_id}-market-analyser-reports"
  location                    = var.region
  uniform_bucket_level_access = true
  versioning { enabled = true }
}

# ── Secret Manager (values populated out-of-band, not in TF state) ───────────
resource "google_secret_manager_secret" "secrets" {
  for_each = toset([
    "secret-key", "database-url", "redis-url", "redis-host-port",
    "mongodb-url", "celery-broker-url", "celery-result-backend",
    "anthropic-api-key", "jwt-private-key", "jwt-public-key",
    "field-encryption-key", "alpha-vantage-api-key", "sendgrid-api-key",
    "firebase-credentials",
  ])
  secret_id  = each.value
  replication { auto {} }
  depends_on = [google_project_service.apis]
}

# ── Cloud Armor WAF policy ───────────────────────────────────────────────────
resource "google_compute_security_policy" "armor" {
  name = "market-analyser-armor"

  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    description = "default allow"
  }
  rule {
    action   = "rate_based_ban"
    priority = 1000
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"
      rate_limit_threshold {
        count        = 600
        interval_sec = 60
      }
    }
    description = "per-IP rate limit"
  }
}

# ── Optional: GKE Autopilot cluster (deployment_target = "gke") ──────────────
resource "google_container_cluster" "gke" {
  count            = var.deployment_target == "gke" ? 1 : 0
  name             = "market-analyser"
  location         = var.region
  enable_autopilot = true
  network          = google_compute_network.vpc.id
  subnetwork       = google_compute_subnetwork.subnet.id

  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }
  depends_on = [google_project_service.apis]
}
