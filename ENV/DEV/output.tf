output "vpc_id" {
  value = module.vpc.vpc_id
}

output "alb_dns_name" {
  value = module.alb.alb_dns_name
}

output "openvpn_public_ip" {
  value = module.openvpn.openvpn_public_ip
}

output "rds_endpoint" {
  value = module.rds.rds_endpoint
}

output "certificate_arn" {
  value = module.acm_cloudfront.certificate_arn
}

output "cloudfront_domain_name" {
  value = module.cloudfront.cloudfront_domain_name
}

output "app_secret_arn" {
  value = module.secrets_manager.secret_arn
}

output "app_secret_name" {
  value = module.secrets_manager.secret_name
}