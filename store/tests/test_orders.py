from django.contrib.auth import get_user_model
from model_bakery import baker
from rest_framework import status
import pytest

from store.models import Cart, CartItem, Product


@pytest.fixture
def customer_with_cart(api_client):
    """A logged-in customer whose cart holds 2 of one product."""
    user = baker.make(get_user_model())
    api_client.force_authenticate(user=user)
    product = baker.make(Product, unit_price=10, inventory=5)
    cart = baker.make(Cart)
    baker.make(CartItem, cart=cart, product=product, quantity=2)
    return cart, product


@pytest.fixture
def place_order(api_client):
    def do_place_order(cart):
        return api_client.post('/store/orders/', {'cart_id': str(cart.id)})
    return do_place_order


@pytest.mark.django_db
class TestPlaceOrder:
    def test_if_cart_is_valid_returns_order_with_cart_items(self, customer_with_cart, place_order):
        cart, product = customer_with_cart

        response = place_order(cart)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data['items']) == 1
        assert response.data['items'][0]['product']['id'] == product.id
        assert response.data['items'][0]['quantity'] == 2

    def test_if_order_is_placed_it_appears_in_customers_orders(self, api_client, customer_with_cart, place_order):
        cart, _ = customer_with_cart

        order_id = place_order(cart).data['id']
        response = api_client.get('/store/orders/')

        assert response.status_code == status.HTTP_200_OK
        assert [order['id'] for order in response.data] == [order_id]

    def test_if_order_is_placed_cart_is_no_longer_available(self, api_client, customer_with_cart, place_order):
        cart, _ = customer_with_cart

        place_order(cart)
        response = api_client.get(f'/store/carts/{cart.id}/')

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestPlaceOrderWithInvalidCart:
    @pytest.fixture(autouse=True)
    def logged_in_customer(self, api_client):
        api_client.force_authenticate(user=baker.make(get_user_model()))

    def test_if_cart_does_not_exist_returns_400(self, api_client):
        cart = baker.make(Cart)
        cart_id = str(cart.id)
        cart.delete()

        response = api_client.post('/store/orders/', {'cart_id': cart_id})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['cart_id'] is not None
        assert api_client.get('/store/orders/').data == []

    def test_if_cart_is_empty_returns_400(self, api_client):
        cart = baker.make(Cart)

        response = api_client.post('/store/orders/', {'cart_id': str(cart.id)})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['cart_id'] is not None
        assert api_client.get('/store/orders/').data == []

    def test_if_cart_id_is_not_a_uuid_returns_400(self, api_client):
        response = api_client.post('/store/orders/', {'cart_id': 'abc'})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['cart_id'] is not None


@pytest.mark.django_db
class TestOrderConfirmationEmail:
    @pytest.fixture
    def customer_with_mug_in_cart(self, api_client):
        user = baker.make(get_user_model(), email='ada@example.com', first_name='Ada')
        api_client.force_authenticate(user=user)
        product = baker.make(Product, title='Blue Mug', unit_price=12, inventory=5)
        cart = baker.make(Cart)
        baker.make(CartItem, cart=cart, product=product, quantity=2)
        return cart

    def test_if_order_is_placed_customer_gets_confirmation_email(
            self, customer_with_mug_in_cart, place_order, celery_eager,
            django_capture_on_commit_callbacks, mailoutbox):
        with django_capture_on_commit_callbacks(execute=True):
            response = place_order(customer_with_mug_in_cart)

        assert response.status_code == status.HTTP_200_OK
        assert len(mailoutbox) == 1
        email = mailoutbox[0]
        assert email.to == ['ada@example.com']
        assert f"#{response.data['id']}" in email.subject
        assert 'Ada' in email.body
        assert '2 x Blue Mug' in email.body

    def test_if_order_is_placed_email_has_html_version(
            self, customer_with_mug_in_cart, place_order, celery_eager,
            django_capture_on_commit_callbacks, mailoutbox):
        with django_capture_on_commit_callbacks(execute=True):
            place_order(customer_with_mug_in_cart)

        html, content_type = mailoutbox[0].alternatives[0]
        assert content_type == 'text/html'
        assert 'Blue Mug' in html

    def test_if_order_fails_no_email_is_sent(
            self, api_client, customer_with_mug_in_cart, celery_eager,
            django_capture_on_commit_callbacks, mailoutbox):
        empty_cart = baker.make(Cart)

        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post('/store/orders/', {'cart_id': str(empty_cart.id)})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert mailoutbox == []

    def test_if_email_cannot_be_queued_order_still_succeeds_and_admins_are_alerted(
            self, api_client, customer_with_mug_in_cart, place_order, monkeypatch,
            django_capture_on_commit_callbacks, mailoutbox, settings):
        from store import tasks

        def broker_is_down(*args, **kwargs):
            raise ConnectionError('Redis is not running')
        monkeypatch.setattr(tasks.send_order_confirmation, 'delay', broker_is_down)

        with django_capture_on_commit_callbacks(execute=True):
            response = place_order(customer_with_mug_in_cart)

        assert response.status_code == status.HTTP_200_OK
        assert [o['id'] for o in api_client.get('/store/orders/').data] == [response.data['id']]
        assert not any('ada@example.com' in email.to for email in mailoutbox)
        assert any(email.to == [address for _, address in settings.ADMINS] for email in mailoutbox)
