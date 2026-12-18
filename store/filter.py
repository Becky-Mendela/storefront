import django_filters
from rest_framework import filters

from store.models import Product

class ProductFilter(django_filters.FilterSet):
    last_update = django_filters.DateFilter(field_name='last_update__date')
    class Meta:
        model = Product
        fields = {'title': ['iexact', 'icontains'], 
                'unit_price': ['gt', 'lt', 'range'],
                'last_update':['gt', 'lt', 'exact']
        }


class InventoryFilter(filters.BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):
        return queryset.filter(inventory__gt=0)
    