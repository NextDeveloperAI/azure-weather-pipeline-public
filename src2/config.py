import os
from pathlib import Path

from azure.identity import ClientSecretCredential, DefaultAzureCredential


_ENV_LOADED = False


def _load_env_files():
    global _ENV_LOADED
    if _ENV_LOADED:
        return

    repo_root = Path(__file__).resolve().parent.parent
    env_path = repo_root / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

    _ENV_LOADED = True


def get_env(name, default=None, required=False):
    _load_env_files()
    value = os.getenv(name, default)
    if required and not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def get_azure_credential():
    _load_env_files()
    client_id = os.getenv("AZURE_CLIENT_ID")
    client_secret = os.getenv("AZURE_CLIENT_SECRET")
    tenant_id = os.getenv("AZURE_TENANT_ID")
    if client_id and client_secret and tenant_id:
        return ClientSecretCredential(tenant_id=tenant_id, client_id=client_id, client_secret=client_secret)
    return DefaultAzureCredential()


def get_adls_credential():
    _load_env_files()
    account_key = os.getenv("ADLS_ACCOUNT_KEY")
    if account_key:
        return account_key
    return get_azure_credential()


def build_dated_adls_directory(base_directory, run_date):
    normalized = base_directory.strip().strip("/")
    if not normalized:
        raise ValueError("ADLS_DIRECTORY must not be empty.")

    parts = [part for part in normalized.split("/") if part]
    if len(parts) >= 3 and len(parts[-3]) == 4 and parts[-3].isdigit() and len(parts[-2]) == 2 and parts[-2].isdigit() and len(parts[-1]) == 2 and parts[-1].isdigit():
        parts = parts[:-3]

    return "/".join(parts + run_date.split("-"))
