locals {
  name = "cloudledger-lab"
}
resource "aws_iam_role" "dispatcher" {
  name = "${local.name}-dispatch"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole"
  }] })
}
resource "aws_iam_role_policy" "dispatch" {
  role = aws_iam_role.dispatcher.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["dynamodb:DescribeStream", "dynamodb:GetRecords", "dynamodb:GetShardIterator", "dynamodb:ListStreams"], Resource = aws_dynamodb_table.jobs.stream_arn },
    { Effect = "Allow", Action = "sqs:SendMessage", Resource = [aws_sqs_queue.jobs.arn, aws_sqs_queue.failed.arn] }
  ] })
}
resource "aws_lambda_function" "dispatch" {
  filename         = "../.venv/dispatch.zip"
  source_code_hash = filebase64sha256("../.venv/dispatch.zip")
  function_name    = "${local.name}-dispatch"
  role             = aws_iam_role.dispatcher.arn
  handler          = "dispatch.handler"
  runtime          = "python3.13"
  timeout          = 15
  environment {
    variables = { QUEUE = aws_sqs_queue.jobs.url }
  }
  depends_on = [aws_iam_role_policy.dispatch]
}
resource "aws_lambda_event_source_mapping" "jobs" {
  event_source_arn       = aws_dynamodb_table.jobs.stream_arn
  function_name          = aws_lambda_function.dispatch.arn
  starting_position      = "TRIM_HORIZON"
  batch_size             = 10
  maximum_retry_attempts = 3
  destination_config {
    on_failure { destination_arn = aws_sqs_queue.failed.arn }
  }
}
resource "aws_iam_role" "worker" {
  name = "${local.name}-worker"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole"
  }] })
}
resource "aws_iam_role_policy" "worker" {
  role = aws_iam_role.worker.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["sqs:ReceiveMessage", "sqs:ChangeMessageVisibility", "sqs:DeleteMessage"], Resource = aws_sqs_queue.jobs.arn },
    { Effect = "Allow", Action = ["dynamodb:GetItem", "dynamodb:UpdateItem"], Resource = aws_dynamodb_table.jobs.arn },
    { Effect = "Allow", Action = "s3:GetObject", Resource = ["${aws_s3_bucket.files.arn}/input/*", "${aws_s3_bucket.files.arn}/bundle.zip"] },
    { Effect = "Allow", Action = "s3:PutObject", Resource = "${aws_s3_bucket.files.arn}/output/*" }
  ] })
}
resource "aws_iam_instance_profile" "worker" {
  name = "${local.name}-worker"
  role = aws_iam_role.worker.name
}
data "aws_vpc" "default" { default = true }
data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}
resource "aws_security_group" "worker" {
  name_prefix = "${local.name}-"
  vpc_id      = data.aws_vpc.default.id
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}
resource "aws_launch_template" "worker" {
  name_prefix            = "${local.name}-"
  image_id               = nonsensitive(data.aws_ssm_parameter.ami.value)
  instance_type          = "t3.micro"
  vpc_security_group_ids = [aws_security_group.worker.id]
  iam_instance_profile { name = aws_iam_instance_profile.worker.name }
  metadata_options { http_tokens = "required" }
  credit_specification { cpu_credits = "standard" }
  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "${local.name}-worker" }
  }
  user_data = base64encode(<<-SCRIPT
    #!/bin/bash
    set -eu
    mkdir -p /opt/ledger
    cd /opt/ledger
    aws s3 cp s3://${aws_s3_bucket.files.id}/bundle.zip bundle.zip --region ap-southeast-2
    python3 -m zipfile -e bundle.zip .
    cat > /etc/systemd/system/ledger.service <<UNIT
    [Unit]
    After=network-online.target
    [Service]
    User=ec2-user
    WorkingDirectory=/opt/ledger
    Environment=AWS_DEFAULT_REGION=ap-southeast-2 BUCKET=${aws_s3_bucket.files.id} QUEUE=${aws_sqs_queue.jobs.url} TABLE=${aws_dynamodb_table.jobs.name}
    ExecStart=/usr/bin/python3 /opt/ledger/consumer.py
    Restart=on-failure
    RestartSec=3
    [Install]
    WantedBy=multi-user.target
    UNIT
    systemctl daemon-reload
    systemctl enable --now ledger
    sleep 2
    journalctl -u ledger -n 12 --no-pager >/dev/console
  SCRIPT
  )
}
resource "aws_autoscaling_group" "workers" {
  name                = "${local.name}-workers"
  min_size            = 0
  max_size            = 2
  desired_capacity    = 0
  vpc_zone_identifier = data.aws_subnets.default.ids
  launch_template {
    id      = aws_launch_template.worker.id
    version = "$Latest"
  }
  depends_on = [aws_iam_role_policy.worker]
}
output "lab" {
  value = { bucket = aws_s3_bucket.files.id, table = aws_dynamodb_table.jobs.name, queue = aws_sqs_queue.jobs.url, asg = aws_autoscaling_group.workers.name, dlq = aws_sqs_queue.failed.url }
}
