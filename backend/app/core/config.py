from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql://app:app_pw@localhost:5432/flmap"
    map_default_bbox: str = "-80.40,25.50,-80.05,25.90"
    dbpr_cache_ttl_hours: int = 72
    mdc_arcgis_url: str = "https://services.arcgis.com/8Pc9XBTAsYuxx9Ny/arcgis/rest/services/Building_Permit/FeatureServer/0"
    miami_arcgis_url: str = "https://services.arcgis.com/8Pc9XBTAsYuxx9Ny/arcgis/rest/services/Building_Permits/FeatureServer/0"

    # Task queue
    tasks_redis_url: str = "redis://localhost:6379/0"
    admin_api_key: str = "change_me"

    # Optional AI agents
    llm_provider: str = "none"   # "openai" or "none"
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4.1-mini"

    class Config:
        env_prefix = ""
        case_sensitive = False

settings = Settings()
