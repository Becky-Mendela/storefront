from django.contrib import admin, messages
from django.db import models
from django.db.models.aggregates import Count   
from django.urls import reverse
from django.utils.html import format_html, urlencode

from .models import Collection, Customer, Order, Product, ProductImage

# Register your models here.

class ProductFilter(admin.SimpleListFilter):
    title = 'inventory_stock'
    parameter_name = 'inventory'

    def lookups(self, request, model_admin):
        return [
            ('low_stock', 'Low Stock'),
            ('high_stock', 'High Stock')
        ]

    def queryset(self, request, queryset):
        if self.value() == 'low_stock':
            return queryset.filter(inventory__lte=50)
        elif self.value() == 'high_stock':
            return queryset.filter(inventory__gt=50)
        
        return queryset

class ProductImageInline(admin.TabularInline):
    model = ProductImage
    readonly_fields = ['thumbnail']

    def thumbnail(self, instance):
        if instance.image.name != '':
            return format_html(
                '<img src="{}" class="thumbnail"/>',
                instance.image.url
            )
        return ''

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    actions = ['clear_inventory']
    inlines = [ProductImageInline]
    list_display = ['id', 'title', 'unit_price', 'collection_title', 'inventory_status']
    list_editable = ['unit_price']
    list_per_page = 10
    list_filter = ['collection', 'last_update', ProductFilter]
    list_select_related = ['collection']

    def collection_title(self,product):
        return product.collection

    @admin.display(ordering='inventory')
    def inventory_status(self,product:Product):
        if product.inventory <=50:
            return 'LOW'
        elif product.inventory > 50:
            return 'OK'

    @admin.action(description='clear inventory')          
    def clear_inventory(self,request,queryset):           
         product_count = queryset.update(inventory=0)      
         self.message_user(                                
             request,                                      
             f"{product_count} were successfully updated.",
             messages.ERROR                                
         )   

    class Media:
        css = {
            'all': ['styles.css']
        }                                           

@admin.register(Collection)             
class CollecitonAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'product_count']

    def product_count(self,collection:Collection):
        url = (
            reverse('admin:store_product_changelist')
            + '?'
            + urlencode({
                'collection_id':str(collection.id)
            })
        )

        return format_html('<a href="{}">{}<a/>',url,collection.product_count)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(product_count=Count('products')) 
     
@admin.register(Customer)             
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['id', 'first_name','last_name', 'membership', 'order_count'] 
    list_editable = ['membership']  
    search_fields = ['first_name__istartswith', 'last_name__iendswith']                          

    def order_count(self,customer:Customer):
        url = (
            reverse('admin:store_order_changelist')
            + '?'
            + urlencode({
                'customer_id': str(customer.id)
            })
        )

        return format_html('<a href="{}">{}<a/>', url, customer.order_count)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(order_count=Count('order'))
    
@admin.register(Order)             
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'placed_at', 'payment_status', 'customer']  

