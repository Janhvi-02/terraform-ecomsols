output "openvpn_public_ip" {
  value = aws_eip.openvpn_eip.public_ip
}