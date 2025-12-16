import os
from cryptography.fernet import Fernet

from starlette.config import Config

config = Config()

# Get the project root directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Settings:
    # Database configuration
    DATABASE_PATH = config("DATABASE_PATH", cast=str, default=os.path.join(PROJECT_ROOT, "emails.db"))
    CREDENTIALS_JSON_PATH = config("CREDENTIALS_JSON_PATH", cast=str,
                                   default=os.path.join(PROJECT_ROOT, "credentials.json"))
    REDIRECT_HOST = config("REDIRECT_HOST", cast=str, default="localhost")
    REDIRECT_PORT = config("REDIRECT_PORT", cast=int, default=8080)
    SAMPLE_RULES_JSON_FILE_PATH = config("SAMPLE_RULES_JSON_FILE_PATH", cast=str,
                                         default=os.path.join(PROJECT_ROOT, "app/migrations/sample_rules.json"))
    
    # Encryption key for credentials (base64 encoded)
    # Generate a new key with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    ENCRYPTION_KEY = config("ENCRYPTION_KEY", cast=str, default='NUPCepu7YzDhL_Ht9_BYcjQGUnxsQKKvDHpVFkN8PXE='
                           # default=Fernet.generate_key().decode()
    )


settings = Settings()
