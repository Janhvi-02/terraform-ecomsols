# terraform {
#   backend "s3" {
#     bucket         = "ecomsols-dev-terraform-state"
#     key            = "dev/terraform.tfstate"
#     region         = "ap-south-1"
#     dynamodb_table = "ecomsols-dev-terraform-lock"
#     encrypt        = true
#   }
# }