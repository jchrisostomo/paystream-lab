data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["firehose.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "firehose" {
  name               = "paystream-firehose-role"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "access" {
  statement {
    actions = [
      "kinesis:DescribeStream",
      "kinesis:GetShardIterator",
      "kinesis:GetRecords",
      "kinesis:ListShards",
    ]
    resources = [var.kinesis_stream_arn]
  }

  statement {
    actions = [
      "s3:AbortMultipartUpload",
      "s3:GetBucketLocation",
      "s3:GetObject",
      "s3:ListBucket",
      "s3:ListBucketMultipartUploads",
      "s3:PutObject",
    ]
    resources = [var.bronze_bucket_arn, "${var.bronze_bucket_arn}/*"]
  }
}

resource "aws_iam_role_policy" "firehose" {
  name   = "paystream-firehose-policy"
  role   = aws_iam_role.firehose.id
  policy = data.aws_iam_policy_document.access.json
}

resource "aws_kinesis_firehose_delivery_stream" "cdc" {
  name        = "paystream-cdc-to-s3"
  destination = "extended_s3"

  kinesis_source_configuration {
    kinesis_stream_arn = var.kinesis_stream_arn
    role_arn           = aws_iam_role.firehose.arn
  }

  extended_s3_configuration {
    role_arn           = aws_iam_role.firehose.arn
    bucket_arn         = var.bronze_bucket_arn
    prefix             = "cdc/"
    buffering_size     = 1
    buffering_interval = 60
  }

  depends_on = [aws_iam_role_policy.firehose]
}
