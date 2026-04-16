import json

import requests
from azure.storage.filedatalake import DataLakeServiceClient

from src2.config import get_adls_credential


def get_adls_service_client(account_name, credential=None):
    if credential is None:
        credential = get_adls_credential()

    account_url = f"https://{account_name}.dfs.core.windows.net"
    return DataLakeServiceClient(account_url=account_url, credential=credential)


def fetch_noaa_observation(api_url):
    headers = {
        "Accept": "application/geo+json",
        "User-Agent": "azure-weather-pipeline/1.0",
    }
    response = requests.get(api_url, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def write_json_to_adls(account_name, filesystem, directory, filename, payload, credential=None):
    service_client = get_adls_service_client(account_name, credential=credential)
    fs_client = service_client.get_file_system_client(filesystem)
    if not fs_client.exists():
        fs_client.create_file_system()

    dir_client = fs_client.get_directory_client(directory)
    if not dir_client.exists():
        dir_client.create_directory()

    file_client = dir_client.get_file_client(filename)
    file_client.upload_data(json.dumps(payload, indent=2), overwrite=True)
    return file_client.url


def upload_noaa_observation(account_name, directory, filename, payload, filesystem="raw"):
    return write_json_to_adls(account_name, filesystem, directory, filename, payload)


def list_adls_files(account_name, filesystem, directory, credential=None):
    service_client = get_adls_service_client(account_name, credential=credential)
    fs_client = service_client.get_file_system_client(filesystem)
    paths = fs_client.get_paths(path=directory)
    return [path.name for path in paths if not path.is_directory]


def read_json_from_adls(account_name, filesystem, file_path, credential=None):
    service_client = get_adls_service_client(account_name, credential=credential)
    file_client = service_client.get_file_system_client(filesystem).get_file_client(file_path)
    payload = file_client.download_file().readall()
    return json.loads(payload)


def delete_adls_file(account_name, filesystem, file_path, credential=None):
    service_client = get_adls_service_client(account_name, credential=credential)
    file_client = service_client.get_file_system_client(filesystem).get_file_client(file_path)
    file_client.delete_file()


def move_adls_json_file(account_name, source_filesystem, source_file_path, target_filesystem, target_directory, credential=None):
    payload = read_json_from_adls(account_name, source_filesystem, source_file_path, credential=credential)
    filename = source_file_path.rsplit("/", 1)[-1]
    target_url = write_json_to_adls(
        account_name=account_name,
        filesystem=target_filesystem,
        directory=target_directory,
        filename=filename,
        payload=payload,
        credential=credential,
    )
    delete_adls_file(account_name, source_filesystem, source_file_path, credential=credential)
    return target_url
