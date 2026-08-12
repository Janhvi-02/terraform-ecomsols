variable "project_name" {}
variable "environment" {}

variable "private_db_subnet_ids" {
  type = list(string)
}

variable "rds_sg_id" {}
variable "db_username" {}
variable "db_password" {
  type      = string
  default   = null
  sensitive = true
}