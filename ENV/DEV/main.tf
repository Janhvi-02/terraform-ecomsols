data "aws_secretsmanager_secret_version" "app_secret" {
  secret_id = module.secrets_manager.secret_arn
}

locals {
  existing_secret_json = try(jsondecode(data.aws_secretsmanager_secret_version.app_secret.secret_string), {})
  resolved_db_username = coalesce(
    var.db_username,
    try(local.existing_secret_json.db_username, null),
    try(local.existing_secret_json.username, null),
    try(local.existing_secret_json.DB_USERNAME, null)
  )
  resolved_db_password = coalesce(
    var.db_password,
    try(local.existing_secret_json.db_password, null),
    try(local.existing_secret_json.password, null),
    try(local.existing_secret_json.DB_PASSWORD, null)
  )
  secret_payload = merge(
    local.existing_secret_json != null ? local.existing_secret_json : {},
    {
      db_username = local.resolved_db_username
      db_password = local.resolved_db_password
    }
  )
}

resource "aws_secretsmanager_secret_version" "app_secret_version" {
  secret_id     = module.secrets_manager.secret_arn
  secret_string = jsonencode(local.secret_payload)
}

module "vpc" {
  source = "../../Modules/vpc"

  project_name             = var.project_name
  environment              = var.environment
  vpc_cidr                 = var.vpc_cidr
  public_subnet_cidrs      = var.public_subnet_cidrs
  private_app_subnet_cidrs = var.private_app_subnet_cidrs
  private_db_subnet_cidrs  = var.private_db_subnet_cidrs
}

module "security_groups" {
  source = "../../Modules/security-groups"

  project_name = var.project_name
  environment  = var.environment
  vpc_id       = module.vpc.vpc_id
  my_ip        = var.my_ip
  app_port     = var.app_port
}

module "openvpn" {
  source = "../../Modules/openvpn"

  project_name      = var.project_name
  environment       = var.environment
  openvpn_ami_id    = var.openvpn_ami_id
  instance_type     = "t3.small"
  key_name          = var.key_name
  public_subnet_id  = module.vpc.public_subnet_ids[0]
  security_group_id = module.security_groups.openvpn_sg_id
}

module "alb" {
  source = "../../Modules/alb"

  project_name      = var.project_name
  environment       = var.environment
  vpc_id            = module.vpc.vpc_id
  public_subnet_ids = module.vpc.public_subnet_ids
  alb_sg_id         = module.security_groups.alb_sg_id
  app_port          = var.app_port
  health_check_path = var.health_check_path
  certificate_arn   = module.acm.certificate_arn
}

# module "ec2" {
#  source = "../../Modules/ec2"
#
#  project_name      = var.project_name
#  environment       = var.environment
#  app_ami_id        = var.app_ami_id
#  instance_type     = "t3.medium"
#  private_subnet_id = module.vpc.private_app_subnet_ids[0]
#  app_sg_id         = module.security_groups.app_sg_id
#  key_name          = var.key_name
#  target_group_arn  = module.alb.target_group_arn
#  app_port          = var.app_port
#  secret_arn        = module.secrets_manager.secret_arn
#}

module "asg" {
  source = "../../Modules/asg"

  project_name       = var.project_name
  environment        = var.environment
  app_ami_id         = var.app_ami_id
  instance_type      = "t3.medium"
  private_subnet_ids = module.vpc.private_app_subnet_ids
  app_sg_id          = module.security_groups.app_sg_id
  key_name           = var.key_name
  target_group_arn   = module.alb.target_group_arn
  min_size           = 0
  max_size           = 0
  desired_capacity   = 0
  secret_arn         = module.secrets_manager.secret_arn
}

module "rds" {
  source = "../../Modules/rds"

  project_name          = var.project_name
  environment           = var.environment
  private_db_subnet_ids = module.vpc.private_db_subnet_ids
  rds_sg_id             = module.security_groups.rds_sg_id
  db_username           = local.resolved_db_username
  db_password           = local.resolved_db_password
}

module "s3" {
  source = "../../Modules/s3"

  project_name = var.project_name
  environment  = var.environment
}

module "acm" {
  source = "../../Modules/acm"

  domain_name    = var.domain_name
  hosted_zone_id = var.hosted_zone_id
  region         = "ap-south-1"
}

module "acm_cloudfront" {
  source = "../../Modules/acm"

  domain_name    = var.domain_name
  hosted_zone_id = var.hosted_zone_id
  region         = "us-east-1"
}

module "cloudfront" {
  source = "../../Modules/cloudfront"

  project_name    = var.project_name
  environment     = var.environment
  alb_dns_name    = module.alb.alb_dns_name
  s3_bucket_name  = module.s3.uploads_bucket_name
  domain_name     = var.domain_name
  certificate_arn = module.acm_cloudfront.certificate_arn
}


module "waf" {
  source = "../../Modules/waf"

  project_name = var.project_name
  environment  = var.environment
  alb_arn      = module.alb.alb_arn
}

module "route53" {
  source = "../../Modules/route53"

  domain_name               = var.domain_name
  hosted_zone_id            = var.hosted_zone_id
  cloudfront_domain_name    = module.cloudfront.cloudfront_domain_name
  cloudfront_hosted_zone_id = module.cloudfront.cloudfront_hosted_zone_id
}

module "secrets_manager" {
  source = "../../Modules/secrets manager"

  project_name = var.project_name
  environment  = var.environment
}