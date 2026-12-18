from rest_framework import status
from rest_framework.test import APIClient
from model_bakery import baker
import pytest

from store.models import Collection, Product

@pytest.fixture
def create_collection(api_client):
    def do_create_collection(collection):
        return api_client.post('/store/collections/', collection)
    return do_create_collection

@pytest.mark.django_db
class TestCreateCollection:
    # @pytest.mark.skip
    def test_if_user_is_anonymous_returns_401(self,create_collection):
        # AAA (Arrange, Act, Assert)

        # Act 
        response = create_collection({ 'title': 'a'})

        # Assert
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_if_user_is_not_admin_returns_403(self,authenticate, create_collection):                                                  
        # api_client.force_authenticate(user={})
        authenticate()

        response = create_collection({ 'title': 'a'})
                                                               
        assert response.status_code == status.HTTP_403_FORBIDDEN 

    def test_if_data_is_invalid_returns_400(self, authenticate, create_collection):                                                                                                                                              
        authenticate(is_staff=True)                             
                                                                                                                                       
        response = create_collection({ 'title': ''}) 
                                                                        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['title'] is not None   

    def test_if_data_is_valid_returns_201(self, authenticate, create_collection):                   
        # client = APIClient()                                                                                                                                                                                                                                          
        # api_client.force_authenticate(user=User(is_staff=True))
        authenticate(is_staff=True)
                                                                                                                                       
        response = create_collection({ 'title': 'a'}) 
                                                                        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['id'] > 0  

@pytest.mark.django_db
class TestCreateProduct:
    def test_if_user_is_anonymous_returns_401(self, api_client):
        # product = baker.make(Product)
        # print(product.__dict__)
        # assert False

        response = api_client.post('/store/products/', { 'title': 'a' })

        assert response.status_code == status.HTTP_401_UNAUTHORIZED 
 
    def test_if_user_is_not_admin_returns_403(self, authenticate, api_client):
        authenticate()

        response = api_client.post('/store/products/', { 'title': 'a' })

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_if_data_is_invalid_returns_400(self, authenticate, api_client):
        authenticate(is_staff=True)

        response = api_client.post('/store/products/', { 'title': '' })

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data['title'] is not None

    def test_if_data_is_valid_returns_201(self, authenticate, api_client):
        authenticate(is_staff=True)
        collection = baker.make(Collection)

        response = api_client.post('/store/products/', {
            'title': 'a',
            'slug': 'a',
            'unit_price': 10,
            'inventory': 1,
            'collection': collection.id,
        })

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data['id'] > 0
