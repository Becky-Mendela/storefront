import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from model_bakery import baker
from PIL import Image
from rest_framework import status
import pytest

from store.models import Product, ProductImage, Review


@pytest.fixture
def product():
    return baker.make(Product)


@pytest.fixture
def login(api_client):
    def do_login(is_staff=False, **user_fields):
        user = baker.make(get_user_model(), is_staff=is_staff, **user_fields)
        api_client.force_authenticate(user=user)
        return user
    return do_login


@pytest.fixture
def media_root(settings, tmp_path):
    """Saves uploaded images to a temporary folder instead of the real media folder."""
    settings.MEDIA_ROOT = tmp_path


def make_image_file():
    buffer = io.BytesIO()
    Image.new('RGB', (1, 1)).save(buffer, 'PNG')
    return SimpleUploadedFile('test.png', buffer.getvalue(), content_type='image/png')


@pytest.mark.django_db
class TestProductImages:
    @pytest.fixture
    def images_url(self, product):
        return f'/store/products/{product.id}/images/'

    @pytest.fixture
    def image(self, product, media_root):
        return baker.make(ProductImage, product=product, image=make_image_file())

    @pytest.fixture
    def upload_image(self, api_client, images_url, media_root):
        def do_upload_image():
            return api_client.post(images_url, {'image': make_image_file()}, format='multipart')
        return do_upload_image

    def test_if_user_is_anonymous_can_list_images(self, api_client, images_url, image):
        response = api_client.get(images_url)

        assert response.status_code == status.HTTP_200_OK
        assert [i['id'] for i in response.data] == [image.id]

    def test_if_user_is_anonymous_upload_returns_401(self, api_client, images_url, upload_image):
        response = upload_image()

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert api_client.get(images_url).data == []

    def test_if_user_is_not_admin_upload_returns_403(self, api_client, login, images_url, upload_image):
        login()

        response = upload_image()

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(images_url).data == []

    def test_if_user_is_admin_upload_returns_201(self, api_client, login, images_url, upload_image):
        login(is_staff=True)

        response = upload_image()

        assert response.status_code == status.HTTP_201_CREATED
        assert [i['id'] for i in api_client.get(images_url).data] == [response.data['id']]

    def test_if_user_is_not_admin_delete_returns_403(self, api_client, login, images_url, image):
        login()

        response = api_client.delete(f'{images_url}{image.id}/')

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(f'{images_url}{image.id}/').status_code == status.HTTP_200_OK

    def test_if_user_is_admin_delete_returns_204(self, api_client, login, images_url, image):
        login(is_staff=True)

        response = api_client.delete(f'{images_url}{image.id}/')

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert api_client.get(f'{images_url}{image.id}/').status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestReviews:
    @pytest.fixture
    def reviews_url(self, product):
        return f'/store/products/{product.id}/reviews/'

    @pytest.fixture
    def post_review(self, api_client, reviews_url):
        def do_post_review(name='a'):
            return api_client.post(reviews_url, {'name': name, 'description': 'a'})
        return do_post_review

    @pytest.fixture
    def review_url(self, login, post_review, reviews_url):
        """A review posted through the API by its author, who stays logged in."""
        login()
        review_id = post_review().data['id']
        return f'{reviews_url}{review_id}/'

    def test_if_user_is_anonymous_can_list_reviews(self, api_client, reviews_url, review_url):
        api_client.force_authenticate(user=None)

        response = api_client.get(reviews_url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_if_user_is_anonymous_post_returns_401(self, api_client, reviews_url, post_review):
        response = post_review()

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert api_client.get(reviews_url).data == []

    def test_if_user_is_authenticated_post_returns_201(self, api_client, login, reviews_url, post_review):
        login()

        response = post_review()

        assert response.status_code == status.HTTP_201_CREATED
        assert [r['id'] for r in api_client.get(reviews_url).data] == [response.data['id']]

    def test_if_user_posts_review_name_comes_from_their_account(self, login, post_review):
        login(first_name='Ada', last_name='Lovelace')

        response = post_review(name='Store Manager')

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['name'] == 'Ada Lovelace'

    def test_if_account_has_no_name_review_uses_username(self, login, post_review):
        login(username='ada99', first_name='', last_name='')

        response = post_review(name='Store Manager')

        assert response.data['name'] == 'ada99'

    def test_if_user_is_author_edit_returns_200(self, api_client, review_url):
        response = api_client.patch(review_url, {'description': 'b'})

        assert response.status_code == status.HTTP_200_OK
        assert api_client.get(review_url).data['description'] == 'b'

    def test_if_user_is_author_delete_returns_204(self, api_client, review_url):
        response = api_client.delete(review_url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert api_client.get(review_url).status_code == status.HTTP_404_NOT_FOUND

    def test_if_user_is_not_author_edit_returns_403(self, api_client, login, review_url):
        login()

        response = api_client.patch(review_url, {'description': 'b'})

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(review_url).data['description'] == 'a'

    def test_if_user_is_not_author_delete_returns_403(self, api_client, login, review_url):
        login()

        response = api_client.delete(review_url)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert api_client.get(review_url).status_code == status.HTTP_200_OK

    def test_if_user_is_admin_edit_returns_200(self, api_client, login, review_url):
        login(is_staff=True)

        response = api_client.patch(review_url, {'description': 'b'})

        assert response.status_code == status.HTTP_200_OK
        assert api_client.get(review_url).data['description'] == 'b'

    def test_if_user_is_admin_delete_returns_204(self, api_client, login, review_url):
        login(is_staff=True)

        response = api_client.delete(review_url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert api_client.get(review_url).status_code == status.HTTP_404_NOT_FOUND

    def test_if_review_has_no_author_only_admin_can_edit(self, api_client, login, product, reviews_url):
        review = baker.make(Review, product=product, name='a', description='a')
        review_url = f'{reviews_url}{review.id}/'

        login()
        customer_response = api_client.patch(review_url, {'description': 'b'})
        login(is_staff=True)
        admin_response = api_client.patch(review_url, {'description': 'b'})

        assert customer_response.status_code == status.HTTP_403_FORBIDDEN
        assert admin_response.status_code == status.HTTP_200_OK



@pytest.mark.django_db
class TestMissingProduct:
    @pytest.fixture
    def missing_product_id(self):
        """The ID of a product that existed and was then deleted."""
        product = baker.make(Product)
        product_id = product.id
        product.delete()
        return product_id

    @pytest.fixture
    def reviews_url(self, missing_product_id):
        return f'/store/products/{missing_product_id}/reviews/'

    @pytest.fixture
    def images_url(self, missing_product_id):
        return f'/store/products/{missing_product_id}/images/'

    def test_if_product_does_not_exist_post_review_returns_404(self, api_client, login, reviews_url):
        login()

        response = api_client.post(reviews_url, {'description': 'a'})

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_product_does_not_exist_upload_image_returns_404_and_saves_no_file(self, api_client, login, images_url, media_root, tmp_path):
        login(is_staff=True)

        response = api_client.post(images_url, {'image': make_image_file()}, format='multipart')

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert [f for f in tmp_path.rglob('*') if f.is_file()] == []

    def test_if_product_does_not_exist_list_reviews_returns_404(self, api_client, reviews_url):
        response = api_client.get(reviews_url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_product_does_not_exist_list_images_returns_404(self, api_client, images_url):
        response = api_client.get(images_url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_user_is_anonymous_post_review_returns_401(self, api_client, reviews_url):
        response = api_client.post(reviews_url, {'description': 'a'})

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_if_user_is_anonymous_upload_image_returns_401(self, api_client, images_url, media_root):
        response = api_client.post(images_url, {'image': make_image_file()}, format='multipart')

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestProductIdNotANumber:
    def test_if_product_id_is_not_a_number_list_reviews_returns_404(self, api_client):
        response = api_client.get('/store/products/abc/reviews/')

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_if_product_id_is_not_a_number_list_images_returns_404(self, api_client):
        response = api_client.get('/store/products/abc/images/')

        assert response.status_code == status.HTTP_404_NOT_FOUND
