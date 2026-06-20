variable "project_id" {
  type        = string
  description = "GCP project ID"
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "deployment_target" {
  type        = string
  default     = "cloudrun"
  description = "Either 'cloudrun' or 'gke'. Controls whether a GKE cluster is created."
  validation {
    condition     = contains(["cloudrun", "gke"], var.deployment_target)
    error_message = "deployment_target must be 'cloudrun' or 'gke'."
  }
}

variable "sql_tier" {
  type    = string
  default = "db-custom-2-7680" # 2 vCPU / 7.5 GB; size up for production
}

variable "redis_memory_gb" {
  type    = number
  default = 1
}

variable "db_password" {
  type        = string
  sensitive   = true
  description = "Initial app DB user password (store the resulting DATABASE_URL in Secret Manager)."
}
