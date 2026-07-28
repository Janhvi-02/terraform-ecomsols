resource "aws_instance" "app" {
  ami                         = var.app_ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  vpc_security_group_ids      = [var.app_sg_id]
  key_name                    = var.key_name
  associate_public_ip_address = false

  user_data_replace_on_change = true

  user_data            = <<-EOF
#!/bin/bash
set -e

cat <<'NGINXCONF' > /etc/nginx/sites-available/myappconfig
${var.nginx_conf}
NGINXCONF

nginx -t
systemctl restart nginx
EOF
  iam_instance_profile = aws_iam_instance_profile.ec2_secrets.name

  tags = {
    Name = "ecomsols-app"
  }
}

resource "aws_iam_role" "ec2_secrets" {
  name = "${var.project_name}-${var.environment}-ec2-secrets-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy" "ec2_secrets" {
  name = "${var.project_name}-${var.environment}-ec2-secrets-policy"
  role = aws_iam_role.ec2_secrets.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]
        Resource = var.secret_arn
      },
      {
        Effect = "Allow"
        Action = [
          "kms:Decrypt",
          "kms:DescribeKey"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_iam_instance_profile" "ec2_secrets" {
  name = "${var.project_name}-${var.environment}-ec2-secrets-profile"
  role = aws_iam_role.ec2_secrets.name
}

resource "aws_lb_target_group_attachment" "app_attach" {
  target_group_arn = var.target_group_arn
  target_id        = aws_instance.app.id
  port             = var.app_port
}