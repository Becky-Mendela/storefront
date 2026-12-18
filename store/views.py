from django.db.models.aggregates import Count
from django.shortcuts import render
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import get_object_or_404
from rest_framework.mixins import (CreateModelMixin, DestroyModelMixin, RetrieveModelMixin,
                                   DestroyModelMixin)
from rest_framework.permissions import (DjangoModelPermissions, IsAdminUser,
                                        IsAuthenticated)
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from .filter import InventoryFilter, ProductFilter
from .pagination import CustomPagination
from .permissions import FullDjangoModelPermissions, IsAdminOrReadOnly, IsAuthorOrAdminOrReadOnly, ViewCustomerHistoryPermission
from .models import (Cart, CartItem, Collection, Customer, Order, OrderItem,
                     Product, ProductImage, Review)
from .serializers import (AddCartItemSerializer, CartItemSerializer,
                          CartSerializer, CollectionSerializer,
                          CreateOrderSerializer, CustomerSerializer,
                          OrderItemSerializer, OrderSerializer,
                          ProductImageSerializer, ProductSerializer,
                          ReviewSerializer, UpdateCartItemSerializer,
                          UpdateOrderSerializer)

# Create your views here.

# def product_list(request):
    # taggeditem = TaggedItem.objects.get_tags_for(Product)
# 
    # return render(request, 'index.htms', {'taggeditem':taggeditem})

class ProductViewSet(ModelViewSet):
    queryset = Product.objects.prefetch_related('images').all()
    serializer_class = ProductSerializer
    permission_classes = [IsAdminOrReadOnly]
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend,
                       SearchFilter,
                       OrderingFilter,
                       InventoryFilter]
    # filterset_fields = ['title', 'unit_price']
    filterset_class = ProductFilter
    ordering_fields = ['title', 'description']
    search_fields = ['title', 'collection__title']

    def destroy(self, request, *args, **kwargs):
        if OrderItem.objects.filter(product_id=kwargs['pk']).count() > 0:
             return Response({'error': 'Cannot delete product is associated with orderitems'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        return super().destroy(request, *args, **kwargs)

class ProductImageViewSet(ModelViewSet):
    # queryset = ProductImage.objects.all()
    serializer_class = ProductImageSerializer
    permission_classes = [IsAdminOrReadOnly]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        get_object_or_404(Product, pk=self.kwargs['product_pk'])

    def get_queryset(self):
        return ProductImage.objects.filter(product_id=self.kwargs['product_pk'])

    def get_serializer_context(self):
        return {'product_id':self.kwargs['product_pk']}

class CollectionViewSet(ModelViewSet):
    queryset = Collection.objects.annotate(product_count=Count('products')).all()
    serializer_class = CollectionSerializer
    permission_classes = [IsAdminOrReadOnly]

    def destroy(self, request, *args, **kwargs):
        if Product.objects.filter(collection_id=kwargs['pk']).exists():
            return Response({'error':'Cannot delete collections is associated with products'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        
        return super().destroy(request, *args, **kwargs)

class ReviewViewSet(ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthorOrAdminOrReadOnly]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        get_object_or_404(Product, pk=self.kwargs['product_pk'])

    def get_queryset(self):
        return Review.objects.filter(product_id=self.kwargs['product_pk'])

    def get_serializer_context(self):
        return {'product_id':self.kwargs['product_pk'], 'user':self.request.user}

class CartViewSet(CreateModelMixin,
                  RetrieveModelMixin,
                  DestroyModelMixin,
                  GenericViewSet):
    queryset = Cart.objects.prefetch_related('items__product').all()
    serializer_class = CartSerializer

class CartItemViewSet(ModelViewSet):
    http_method_names = ['get','post','patch','delete']

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        get_object_or_404(Cart, pk=self.kwargs['cart_pk'])

    def get_queryset(self):
        return CartItem.objects \
            .filter(cart_id=self.kwargs['cart_pk']) \
            .select_related('product')
    
    def get_serializer_class(self):                                                                                 
        if self.request.method == 'POST':                       
            return AddCartItemSerializer                        
        elif self.request.method == 'PATCH':                    
            return UpdateCartItemSerializer                     
        return CartItemSerializer

    def get_serializer_context(self):                                               
        return {'cart_id':self.kwargs['cart_pk']}

class CustomerViewSet(ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [DjangoModelPermissions]

    @action(detail=True, permission_classes=[IsAuthenticated, ViewCustomerHistoryPermission])
    def history(self,request, pk):
        customer = self.get_object()
        order = Order.objects.filter(customer=customer)

        serializer = OrderSerializer(order, many=True)

        return Response(serializer.data)

    @action(detail=False, methods=['GET', 'PUT'], permission_classes = [IsAuthenticated])
    def me(self, request):
        customer = Customer.objects.get(user_id = request.user.id)
        if request.method == 'GET':
            serializer = CustomerSerializer(customer)
            return Response(serializer.data)
        elif request.method == 'PUT':
            serializer = CustomerSerializer(customer, data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)

class OrderViewSet(ModelViewSet):
    http_method_names = ['get','patch','post','delete', 'head', 'options']
    
    # serializer_class = OrderSerializer
    def get_permissions(self):
        if self.request.method in ['PATCH', 'DELETE']:
            return [IsAdminUser()]
        return [IsAuthenticated()]
    
    def create(self, request, *args, **kwargs):
        serializer = CreateOrderSerializer(
            data=request.data,
            context= {'user_id':self.request.user.id}
        )
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        serializer = OrderSerializer(order)
        return Response(serializer.data)

    def get_queryset(self):
        user = self.request.user 

        if user.is_staff:
            return Order.objects.all()

        customer_id = Customer.objects.only('pk').get(user_id=user.id)
        return Order.objects.filter(customer_id=customer_id)

    def destroy(self, request, *args, **kwargs):
        if OrderItem.objects.filter(order_id=kwargs['pk']).count() > 0:
            return Response({'error': 'Cannot delete an order is associated with orderitems'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        
        return super().destroy(request, *args, **kwargs)
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return CreateOrderSerializer
        elif self.request.method == 'PATCH':
            return UpdateOrderSerializer
        return OrderSerializer
    
    