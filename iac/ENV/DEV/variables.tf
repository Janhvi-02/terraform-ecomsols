variable "aws_region" {}
variable "project_name" {}
variable "environment" {}

variable "vpc_cidr" {}
variable "public_subnet_cidrs" {
  type = list(string)
}
variable "private_app_subnet_cidrs" {
  type = list(string)
}
variable "private_db_subnet_cidrs" {
  type = list(string)
}

variable "my_ip" {}
variable "key_name" {}

variable "openvpn_ami_id" {}
variable "app_ami_id" {}

variable "instance_type" {}

variable "app_port" {}
variable "health_check_path" {}

variable "db_username" {
  type    = string
  default = null
}
variable "db_password" {
  type      = string
  default   = null
  sensitive = true
}

variable "domain_name" {}
variable "hosted_zone_id" {}