resource "aws_launch_template" "app" {
  name_prefix   = "${var.project_name}-${var.environment}-app-"
  image_id      = var.app_ami_id
  instance_type = var.instance_type
  key_name      = var.key_name

  network_interfaces {
    security_groups = [var.app_sg_id]
  }

  dynamic "iam_instance_profile" {
    for_each = var.secret_arn != "" ? [1] : []
    content {
      name = aws_iam_instance_profile.ec2_secrets.name
    }
  }

  user_data = base64encode(var.user_data)

  tag_specifications {
    resource_type = "instance"

    tags = {
      Name = "${var.project_name}-${var.environment}-app"
    }
  }
}

resource "aws_autoscaling_group" "app" {
  name = "${var.project_name}-${var.environment}-app-asg"

  launch_template {
    id      = aws_launch_template.app.id
    version = "$Latest"
  }

  vpc_zone_identifier       = var.private_subnet_ids
  min_size                  = var.min_size
  max_size                  = var.max_size
  desired_capacity          = var.desired_capacity

  target_group_arns         = [var.target_group_arn]

  health_check_type         = "ELB"
  health_check_grace_period = 300

  instance_refresh {
    strategy = "Rolling"

    preferences {
      min_healthy_percentage = 90
      instance_warmup        = 300
    }
  }

  tag {
    key                 = "Name"
    value               = "${var.project_name}-${var.environment}-app"
    propagate_at_launch = true
  }
}

data "aws_lb_target_group" "app" {
  arn = var.target_group_arn
}

data "aws_lb" "app" {
  arn = tolist(data.aws_lb_target_group.app.load_balancer_arns)[0]
}

resource "aws_autoscaling_policy" "scale_out" {
  name                   = "${var.project_name}-${var.environment}-alb-connection-scale-out"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "StepScaling"
  adjustment_type        = "ChangeInCapacity"

  estimated_instance_warmup = 300

  step_adjustment {
    metric_interval_lower_bound = 0
    scaling_adjustment          = 1
  }
}

resource "aws_autoscaling_policy" "scale_in" {
  name                   = "${var.project_name}-${var.environment}-alb-connection-scale-in"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "StepScaling"
  adjustment_type        = "ChangeInCapacity"

  estimated_instance_warmup = 300

  step_adjustment {
    metric_interval_upper_bound = 0
    scaling_adjustment          = -1
  }
}

resource "aws_cloudwatch_metric_alarm" "traffic_scale_out" {

  alarm_name        = "${var.project_name}-${var.environment}-alb-connection-scale-out"
  alarm_description = "Scale out when ALB active connections exceed threshold"

  namespace   = "AWS/ApplicationELB"
  metric_name = "ActiveConnectionCount"
  statistic   = "Sum"

  period              = 10
  evaluation_periods  = 1
  datapoints_to_alarm = 1

  comparison_operator = "GreaterThanThreshold"
  threshold = 2   # Change to 5 if 2 is too aggressive

  treat_missing_data = "notBreaching"

  dimensions = {
    LoadBalancer = data.aws_lb.app.arn_suffix
  }

  alarm_actions = [
    aws_autoscaling_policy.scale_out.arn
  ]
}

resource "aws_cloudwatch_metric_alarm" "traffic_scale_in" {

  alarm_name        = "${var.project_name}-${var.environment}-alb-connection-scale-in"
  alarm_description = "Scale in when ALB active connections remain below threshold"

  namespace   = "AWS/ApplicationELB"
  metric_name = "ActiveConnectionCount"
  statistic   = "Sum"

  period              = 60
  evaluation_periods  = 5
  datapoints_to_alarm = 5

  comparison_operator = "LessThanThreshold"

  threshold = 1

  treat_missing_data = "notBreaching"

  dimensions = {
    LoadBalancer = data.aws_lb.app.arn_suffix
  }

  alarm_actions = [
    aws_autoscaling_policy.scale_in.arn
  ]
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