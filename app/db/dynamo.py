from pynamodb.connection import Connection
from app.core.config import settings

def get_connection() -> Connection:
    # PynamoDB reads AWS creds from environment/instance role like boto3.
    if settings.dynamo_endpoint_url:
        return Connection(region=settings.aws_region, host=settings.dynamo_endpoint_url)
    return Connection(region=settings.aws_region)