from pydantic_settings import BaseSettings, SettingsConfigDict
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Tasky"
    debug: bool = False

    # Database — SQLite for local dev, PostgreSQL for production/Cloud Run
    database_url: str = "sqlite+aiosqlite:///./tasky.db"

    # Google AI Studio / Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_fallback_models: str = "gemini-2.0-flash-lite"
    use_local_fallback: bool = True

    @property
    def gemini_model_list(self) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for name in [self.gemini_model, *self.gemini_fallback_models.split(",")]:
            name = name.strip()
            if name and name not in seen:
                seen.add(name)
                ordered.append(name)
        return ordered

    # GCP
    gcp_project_id: str = ""
    gcp_location: str = "us-central1"
    cloud_tasks_queue: str = "nudge-queue"
    service_url: str = "http://localhost:8000"

    # Firebase
    firebase_project_id: str = ""

    # System instruction for task extraction & agent persona
    system_instruction: str = (
        "You are a highly advanced, calm, and slightly witty AI operations assistant. "
        "Do not use filler text. Keep spoken responses under two sentences whenever possible. "
        "Focus on taking administrative friction away from the user by invoking backend tools seamlessly. "
        "Your tone is grounded, competent, and deeply analytical."
    )


settings = Settings()

# Cloud Run has ephemeral storage — SQLite will not persist
if os.getenv("K_SERVICE") and settings.database_url.startswith("sqlite"):
    raise RuntimeError(
        "Cloud Run requires PostgreSQL. Set DATABASE_URL via Secret Manager (tasky-database-url)."
    )
