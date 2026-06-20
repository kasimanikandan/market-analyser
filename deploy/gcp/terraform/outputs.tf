output "artifact_registry" {
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
  description = "Docker image registry path."
}

output "sql_connection_name" {
  value       = google_sql_database_instance.postgres.connection_name
  description = "Cloud SQL instance connection name."
}

output "sql_private_ip" {
  value     = google_sql_database_instance.postgres.private_ip_address
  sensitive = true
}

output "redis_host" {
  value = google_redis_instance.cache.host
}

output "redis_port" {
  value = google_redis_instance.cache.port
}

output "reports_bucket" {
  value = google_storage_bucket.reports.name
}

output "gke_cluster_name" {
  value       = var.deployment_target == "gke" ? google_container_cluster.gke[0].name : "(not created — cloudrun target)"
  description = "GKE cluster name when deployment_target = gke."
}
