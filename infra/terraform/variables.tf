variable "region" {
  type    = string
  default = "ap-south-1" # Mumbai
}

variable "domain" {
  type        = string
  description = "Public hostname, e.g. erp.example.com. Must live in the Route 53 zone below."
}

variable "hosted_zone_id" {
  type        = string
  description = "Route 53 hosted zone that contains `domain` (used for the TLS certificate and the DNS record)."
}

variable "github_repo" {
  type        = string
  description = "owner/name of the repo whose Actions may deploy, e.g. shashi/erp-rag."
}

variable "backend_cpu_memory" {
  type = object({ cpu = number, memory = number })
  # The bge-m3 embedding model is loaded in-process: it needs the RAM. 2 vCPU / 8 GB is the floor.
  default = { cpu = 2048, memory = 8192 }
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.medium"
}
