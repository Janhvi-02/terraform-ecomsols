output "cloudfront_domain_name" {
  value = aws_cloudfront_distribution.cdn.domain_name
}

output "cloudfront_hosted_zone_id" {
  value = aws_cloudfront_distribution.cdn.hosted_zone_id
}

output "cloudfront_s3_domain_name" {
  value = aws_cloudfront_distribution.cdn_s3.domain_name
}

output "cloudfront_s3_hosted_zone_id" {
  value = aws_cloudfront_distribution.cdn_s3.hosted_zone_id
}