"""Where the settings of a container come from.

The cluster gives them as environment variables and the VM as a mounted
variables.txt, to the same image.
"""

import configparser
import json
import runpy

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.exceptions import ImproperlyConfigured

from prodekoorg.google_credentials import service_account_credentials
from prodekoorg.settings import base


@pytest.fixture
def variables_txt(monkeypatch):
    """A variables.txt that holds a database host and nothing else."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string("[DB]\nHOST = from-file\n")
    monkeypatch.setattr(base, "config", parser)
    monkeypatch.delenv("DB_HOST", raising=False)
    monkeypatch.delenv("DB_PORT", raising=False)


def test_the_environment_wins_over_the_file(variables_txt, monkeypatch):
    monkeypatch.setenv("DB_HOST", "from-environment")

    assert base.setting("DB_HOST", "DB", "HOST") == "from-environment"


def test_the_file_supplies_what_the_environment_lacks(variables_txt):
    assert base.setting("DB_HOST", "DB", "HOST") == "from-file"


def test_a_setting_in_neither_place_is_refused_by_name(variables_txt):
    with pytest.raises(ImproperlyConfigured, match="DB_PORT"):
        base.setting("DB_PORT", "DB", "PORT")


@pytest.mark.parametrize(
    ("host", "status"), [("10.244.0.12:8000", 200), ("10.244.0.13:8000", 400)]
)
def test_production_admits_only_its_own_ip_address(
    client, settings, monkeypatch, host, status
):
    """The kubelet sends the pod's IP address as the Host header, and a pod
    whose readiness probe gets a 400 never receives traffic."""
    monkeypatch.setattr("socket.gethostbyname", lambda name: "10.244.0.12")
    prod = runpy.run_module("prodekoorg.settings.prod")
    settings.ALLOWED_HOSTS = prod["ALLOWED_HOSTS"]

    assert client.get("/robots.txt", headers={"host": host}).status_code == status


@pytest.fixture(scope="module")
def service_account_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return {
        "client_email": "robot@example.iam.gserviceaccount.com",
        "token_uri": "https://oauth2.googleapis.com/token",
        "private_key": key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode(),
    }


def test_google_credentials_from_the_environment(
    settings, tmp_path, service_account_key
):
    settings.BASE_DIR = tmp_path
    settings.GOOGLE_SERVICE_ACCOUNT_KEY = service_account_key

    credentials = service_account_credentials(subject="someone@prodeko.org")

    assert credentials.service_account_email == service_account_key["client_email"]


def test_google_credentials_from_the_mounted_file(
    settings, tmp_path, service_account_key
):
    settings.BASE_DIR = tmp_path
    settings.GOOGLE_SERVICE_ACCOUNT_KEY = None
    path = tmp_path / "prodekoorg" / "service_account.json"
    path.parent.mkdir()
    path.write_text(json.dumps(service_account_key))

    credentials = service_account_credentials(subject="someone@prodeko.org")

    assert credentials.service_account_email == service_account_key["client_email"]
