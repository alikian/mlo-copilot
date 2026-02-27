from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "MLO Copilot Case Service"
    aws_region: str = "us-west-2"
    dynamo_table_name: str = "mlo_cases"
    # Use this for local DynamoDB (e.g., http://localhost:8000)
    dynamo_endpoint_url: str | None = None

settings = Settings()