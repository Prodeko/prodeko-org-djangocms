import os

from django.conf import settings
from google.oauth2 import service_account


def service_account_credentials(**kwargs):
    """Return the credentials of the Google service account.

    Args:
        **kwargs: Passed on to Credentials, such as subject and scopes.
    """
    key = settings.GOOGLE_SERVICE_ACCOUNT_KEY
    if key is not None:
        return service_account.Credentials.from_service_account_info(key, **kwargs)
    return service_account.Credentials.from_service_account_file(
        os.path.join(settings.BASE_DIR, "prodekoorg/service_account.json"), **kwargs
    )
