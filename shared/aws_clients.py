"""
Centralised boto3 client/resource factory.
Reads config from environment variables so the same code runs locally
(with moto) and in real Lambda.
"""
import os
import boto3

_AWS_REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")


def get_s3_client():
    return boto3.client("s3", region_name=_AWS_REGION)


def get_sqs_client():
    return boto3.client("sqs", region_name=_AWS_REGION)


def get_sns_client():
    return boto3.client("sns", region_name=_AWS_REGION)


def get_dynamodb_resource():
    return boto3.resource("dynamodb", region_name=_AWS_REGION)


def get_dynamodb_table(table_name: str):
    return get_dynamodb_resource().Table(table_name)
