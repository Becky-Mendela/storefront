from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import (Cart, CartItem, Collection, Customer, Order, OrderItem,
                     Product, ProductImage, Review)
from .tasks import send_order_confirmation


class CollectionSerializer(serializers.ModelSerializer):    
                                                                                                          
    product_count = serializers.IntegerField(read_only=True)
                                                                                                                  
    class Meta:                                             
        model = Collection                                  
        fields = ['id', 'title','product_count']            

class ProductImageSerializer(serializers.ModelSerializer):                         
                                                                                                                                                                
    def create(self, validated_data):                                              
        product_id = self.context['product_id']                                    
        return ProductImage.objects.create(product_id=product_id, **validated_data)

    class Meta:                                                                    
        model = ProductImage                                                       
        fields = ['id', 'image']                                                   

class ProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    price_with_tax = serializers.SerializerMethodField(method_name='get_price_after_tax')

    class Meta:
        model = Product
        fields = ['id', 'title', 'slug', 'last_update', 'description', 'inventory', 'unit_price', 'price_with_tax', 'collection', 'images']

    def get_price_after_tax(self,product:Product):
        return product.unit_price * Decimal(1.1)
    
class ReviewSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = Review
        fields = ['id', 'name', 'date', 'description']
        read_only_fields = ['name']

    def create(self, validated_data):
        product_id = self.context['product_id']
        user = self.context['user']
        name = (user.get_full_name() or user.get_username())[:255]
        return Review.objects.create(product_id=product_id, user=user, name=name, **validated_data)

class SimpleProductSerializer(serializers.ModelSerializer):

    class Meta:
        model = Product
        fields = ['id', 'title', 'unit_price']

class CartItemSerializer(serializers.ModelSerializer):
    product = SimpleProductSerializer()                                                  
    total_price = serializers.SerializerMethodField(method_name='get_total_price')

    def get_total_price(self,cart_item:CartItem):
        return cart_item.product.unit_price * cart_item.quantity

    class Meta:                                               
        model = CartItem                                      
        fields = ['id', 'product', 'quantity', 'total_price'] 
    
class CartSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    items = CartItemSerializer(read_only=True,many=True)
    total_price = serializers.SerializerMethodField(method_name='get_total_price')

    def get_total_price(self, cart:Cart):
        return sum([item.product.unit_price * item.quantity for item in cart.items.all()])

    class Meta:
        model = Cart
        fields = ['id', 'items', 'total_price']

class AddCartItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField()

    def validate_product_id  (self, value):
        if not Product.objects.filter (pk=value).exists():
            raise serializers.ValidationError('No product with a given ID was found')
        return value

    def save(self, **kwargs):
        cart_id = self.context['cart_id']
        product_id = self.validated_data['product_id']
        quantity = self.validated_data['quantity']

        try:
            cart_item = CartItem.objects.get(cart_id=cart_id, product_id=product_id)
            cart_item.quantity += quantity
            cart_item.save()
            self.instance = cart_item
        except CartItem.DoesNotExist:
            self.instance = CartItem.objects.create(cart_id=cart_id, **self.validated_data)

        return self.instance

    class Meta:
        model = CartItem
        fields = ['id', 'product_id', 'quantity']

class UpdateCartItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = CartItem
        fields = ['quantity']

class CustomerSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Customer
        fields = ['id', 'user_id', 'phone', 'membership', 'birth_date']

class OrderItemSerializer(serializers.ModelSerializer):
    product = SimpleProductSerializer()

    class Meta: 
        model = OrderItem
        fields = ['id', 'product', 'quantity', 'unit_price']

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(read_only=True,many=True)

    class Meta:
        model = Order
        fields = ['id', 'placed_at', 'payment_status', 'customer', 'items']

class CreateOrderSerializer(serializers.Serializer):
    cart_id = serializers.UUIDField()

    def validate_cart_id(self, cart_id):
        if not Cart.objects.filter(pk=cart_id).exists():
           raise serializers.ValidationError('No cart with the given ID was Found.')
        if CartItem.objects.filter(cart_id=cart_id).count() == 0:
            raise serializers.ValidationError('The cart is empty.')
        return cart_id

    def save(self, **kwargs):

        with transaction.atomic():
            cart_id = self.validated_data['cart_id']

            customer = Customer.objects.get(user_id=self.context['user_id'])
            order = Order.objects.create(customer=customer)
    
            cart_items = CartItem.objects.filter(cart_id=cart_id)
    
            order_item = [
                OrderItem(
                    order=order,
                    product=item.product,
                    unit_price=item.product.unit_price,
                    quantity=item.quantity
                )for item in cart_items
            ]
    
            OrderItem.objects.bulk_create(order_item)
    
            Cart.objects.filter(pk=cart_id).delete()

            transaction.on_commit(lambda: send_order_confirmation.delay(order.id), robust=True)

            return order
    
class UpdateOrderSerializer(serializers.ModelSerializer):

    class Meta:
        model = Order
        fields = ['payment_status']


  
  
  