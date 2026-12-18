from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
import pytest

User = get_user_model()

@pytest.fixture
def api_client():
    return APIClient()

@pytest.fixture
def authenticate(api_client):
    def do_authenticate(is_staff=False):
         return api_client.force_authenticate(user=User(is_staff=is_staff))
    return do_authenticate

@pytest.fixture
def celery_eager():
    """Runs Celery tasks immediately inside the test, with no worker or Redis."""
    from storefront.celery import celery
    old = celery.conf.task_always_eager, celery.conf.task_eager_propagates
    celery.conf.task_always_eager = True
    celery.conf.task_eager_propagates = True
    yield
    celery.conf.task_always_eager, celery.conf.task_eager_propagates = old
