from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"   # ResolveAI/.env


class Settings(BaseSettings):
    aws_access_key_id: str = ''
    aws_secret_access_key: str = ''
    aws_session_token: str = ''
    aws_region: str = 'us-east-1'
    bedrock_chat_model: str = 'amazon.nova-lite-v1:0'
    bedrock_embed_model: str = 'amazon.titan-embed-text-v2:0'
    pinecone_api_key: str = ''
    pinecone_index: str = 'enterprise-multi-agent'
    pinecone_cloud: str = 'aws'
    pinecone_region: str = 'us-east-1'
    database_url: str = ''
    rius_api_key: str = ''
    rius_service_name: str = 'enterprise-multi-agent'
    rius_capture_content: bool = False
    enable_nemo: bool = True

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra='ignore')

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings,
        dotenv_settings, file_secret_settings,
    ):
        # .env now takes priority over shell environment variables
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)


settings = Settings()