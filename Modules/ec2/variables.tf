variable "project_name" {}
variable "environment" {}
variable "app_ami_id" {}
variable "instance_type" {}
variable "private_subnet_id" {}
variable "app_sg_id" {}
variable "key_name" {}
variable "target_group_arn" {}
variable "app_port" {}
variable "secret_arn" {}

variable "nginx_conf" {
  type = string

  default = <<-EOF
server {
    listen 80;
    server_name dev.abhijeetb.site;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

server {
    listen 80;
    server_name abhijeetb.site;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

server {
    listen 80;
    server_name api.abhijeetb.site;

    location / {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
EOF
}