from sqlalchemy.orm import Session

from app.models.app_settings import AppSettings

SETTINGS_ROW_ID = 1

def get_app_settings(db: Session) -> AppSettings:
    return db.get(AppSettings, SETTINGS_ROW_ID) or AppSettings(id = SETTINGS_ROW_ID)

def save_llm_model(db: Session, llm_model: str) -> None:
    settings = get_app_settings(db)
    settings.llm_model = llm_model
    db.add(settings)
    db.commit()

def save_models_dir(db: Session, models_dir: str) -> None:
    settings = get_app_settings(db)
    settings.models_dir = models_dir
    settings.llm_model = None
    db.add(settings)
    db.commit()