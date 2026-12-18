from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from model_bakery import baker
from rest_framework import status
import pytest

from store.models import Order


@pytest.fixture
def make_customer():
    """Creates a user (the signal adds their Customer) with one order."""
    def do_make_customer(**user_fields):
        user = baker.make(get_user_model(), **user_fields)
        order = baker.make(Order, customer=user.customer)
        return user, order
    return do_make_customer


@pytest.fixture
def get_history(api_client):
    def do_get_history(customer_id):
        return api_client.get(f'/store/customers/{customer_id}/history/')
    return do_get_history


@pytest.fixture
def history_staff_user():
    """A staff user who has been granted the 'Can view history' permission."""
    user = baker.make(get_user_model(), is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename='view_history'))
    return user


@pytest.mark.django_db
class TestCustomerHistory:
    def test_if_user_is_anonymous_returns_401(self, make_customer, get_history):
        customer_user, _ = make_customer()

        response = get_history(customer_user.customer.id)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_if_customer_views_own_history_returns_their_orders(self, api_client, make_customer, get_history):
        customer_user, order = make_customer()
        api_client.force_authenticate(user=customer_user)

        response = get_history(customer_user.customer.id)

        assert response.status_code == status.HTTP_200_OK
        assert [o['id'] for o in response.data] == [order.id]

    def test_if_customer_views_another_customers_history_returns_403(self, api_client, make_customer, get_history):
        customer_user, _ = make_customer()
        other_user, _ = make_customer()
        api_client.force_authenticate(user=customer_user)

        response = get_history(other_user.customer.id)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_if_staff_without_permission_views_another_customers_history_returns_403(self, api_client, make_customer, get_history):
        staff_user = baker.make(get_user_model(), is_staff=True)
        other_user, _ = make_customer()
        api_client.force_authenticate(user=staff_user)

        response = get_history(other_user.customer.id)

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_if_authorized_staff_views_another_customers_history_returns_their_orders(self, api_client, make_customer, get_history, history_staff_user):
        other_user, order = make_customer()
        api_client.force_authenticate(user=history_staff_user)

        response = get_history(other_user.customer.id)

        assert response.status_code == status.HTTP_200_OK
        assert [o['id'] for o in response.data] == [order.id]

    def test_if_customer_does_not_exist_returns_404(self, api_client, get_history, history_staff_user):
        api_client.force_authenticate(user=history_staff_user)

        response = get_history(0)

        assert response.status_code == status.HTTP_404_NOT_FOUND
