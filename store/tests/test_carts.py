from model_bakery import baker
from rest_framework import status
import pytest

from store.models import Cart, CartItem, Product


@pytest.fixture
def product():
    return baker.make(Product)


@pytest.fixture
def missing_cart_id():
    """The ID of a cart that existed and was then deleted."""
    cart = baker.make(Cart)
    cart_id = cart.id
    cart.delete()
    return cart_id


@pytest.mark.django_db
class TestCartItems:
    def test_if_cart_exists_add_item_returns_201(self, api_client, product):
        cart = baker.make(Cart)
        items_url = f'/store/carts/{cart.id}/items/'

        response = api_client.post(items_url, {'product_id': product.id, 'quantity': 1})

        assert response.status_code == status.HTTP_201_CREATED
        assert [i['id'] for i in api_client.get(items_url).data] == [response.data['id']]


@pytest.mark.django_db
class TestMissingCart:
    @pytest.fixture
    def items_url(self, missing_cart_id):
        return f'/store/carts/{missing_cart_id}/items/'

    def test_if_cart_does_not_exist_list_items_returns_404(self, api_client, items_url):
        response = api_client.get(items_url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_cart_does_not_exist_add_item_returns_404(self, api_client, items_url, product):
        response = api_client.post(items_url, {'product_id': product.id, 'quantity': 1})

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert not CartItem.objects.filter(product=product).exists()


@pytest.mark.django_db
class TestCartIdNotAUuid:
    items_url = '/store/carts/abc/items/'

    def test_if_cart_id_is_not_a_uuid_list_items_returns_404(self, api_client):
        response = api_client.get(self.items_url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_cart_id_is_not_a_uuid_add_item_returns_404(self, api_client, product):
        response = api_client.post(self.items_url, {'product_id': product.id, 'quantity': 1})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_cart_id_is_not_a_uuid_update_item_returns_404(self, api_client):
        response = api_client.patch(f'{self.items_url}1/', {'quantity': 2})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_cart_id_is_not_a_uuid_delete_item_returns_404(self, api_client):
        response = api_client.delete(f'{self.items_url}1/')

        assert response.status_code == status.HTTP_404_NOT_FOUND
