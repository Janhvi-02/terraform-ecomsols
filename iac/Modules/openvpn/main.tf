resource "aws_instance" "openvpn" {
  ami                         = var.openvpn_ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.public_subnet_id
  vpc_security_group_ids      = [var.security_group_id]
  associate_public_ip_address = true
  key_name                    = var.key_name

  tags = {
    Name = "${var.project_name}-${var.environment}-openvpn"
  }
}

resource "aws_eip" "openvpn_eip" {
  instance = aws_instance.openvpn.id
  domain   = "vpc"

  tags = {
    Name = "${var.project_name}-${var.environment}-openvpn-eip"
  }
}