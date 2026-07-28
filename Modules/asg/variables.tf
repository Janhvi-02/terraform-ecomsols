variable "project_name" {}
variable "environment" {}
variable "app_ami_id" {}
variable "instance_type" {}
variable "private_subnet_ids" {
  type = list(string)
}
variable "app_sg_id" {}
variable "key_name" {}
variable "target_group_arn" {}
variable "secret_arn" {}
variable "min_size" {
  type    = number
  default = 0
}
variable "max_size" {
  type    = number
  default = 0
}
variable "desired_capacity" {
  type    = number
  default = 0
}
variable "user_data" {
  type = string

  default = <<-EOF
#!/bin/bash
set -e

yum update -y
if ! command -v nginx >/dev/null 2>&1; then
  yum install -y nginx
fi

cat > /etc/nginx/conf.d/default.conf <<'NGINX'
server {
  listen 80 default_server;
  server_name _;

  location / {
    default_type text/plain;
    return 200 'OK\n';
  }
}
NGINX

systemctl enable nginx
systemctl restart nginx
EOF
}
