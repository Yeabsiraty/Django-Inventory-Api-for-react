from rest_framework import serializers
from django.db import models
from django.db.models import Sum, F, Value
from django.db.models.functions import Coalesce
from .models import (
    Location, Supplier, Customer, ItemType, Category, InventoryItem,
    Stock, ItemBatch, Purchase, PurchaseItem, Sale, SaleItem,
    StockAdjustment, StockTransfer, StockTransaction
)
from django.db import transaction
from django.core.validators import MinValueValidator

# =========================
# CORE MASTER DATA SERIALIZERS
# =========================

class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = '__all__'
        read_only_fields = ('id',)


class SupplierSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Supplier
        fields = '__all__'
        read_only_fields = ('id', 'created_date')
    
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"


class CustomerSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Customer
        fields = '__all__'
        read_only_fields = ('id', 'created_date')
    
    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"


# serializers.py
from rest_framework import serializers
from .models import InventoryItem, ItemType, Category, Stock

class ItemTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemType
        fields = ['id', 'name', 'description']

class CategorySerializer(serializers.ModelSerializer):
    item_type_name = serializers.CharField(source='item_type.name', read_only=True)
    
    class Meta:
        model = Category
        fields = ['id', 'name', 'item_type', 'item_type_name', 'description']

class InventoryItemListSerializer(serializers.ModelSerializer):
    """Serializer for listing items (optimized for performance)"""
    item_type_name = serializers.CharField(source='item_type.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    
    class Meta:
        model = InventoryItem
        fields = [
            'id', 'sku', 'name', 'item_type', 'item_type_name', 
            'quantity','category', 'category_name', 'cost_price', 'sell_price',
            'reorder_quantity', 'status', 'description'
        ]
    
   

class InventoryItemDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for CRUD operations"""
    item_type_name = serializers.CharField(source='item_type.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    total_stock = serializers.SerializerMethodField()
    
    class Meta:
        model = InventoryItem
        fields = [
            'id', 'sku', 'name', 'item_type', 'item_type_name',
            'category', 'category_name', 'cost_price', 'sell_price',
            'quantity', 'reorder_quantity', 'unit_of_measure', 'weight',
            'dimensions', 'photo', 'status', 'created_date', 'last_updated',
            'description', 'total_stock'
        ]
        read_only_fields = ['created_date', 'last_updated', 'total_stock']
    
    def get_total_stock(self, obj):
        """Calculate total stock across all locations"""
        if hasattr(obj, 'stock_set'):
            return sum(stock.quantity for stock in obj.stock_set.all())
        return obj.quantity
    
    def validate(self, data):
        """Validate business logic"""
        # Ensure sell price is higher than cost price
        cost_price = data.get('cost_price', getattr(self.instance, 'cost_price', None))
        sell_price = data.get('sell_price', getattr(self.instance, 'sell_price', None))
        
        if cost_price and sell_price and sell_price <= cost_price:
            raise serializers.ValidationError({
                'sell_price': 'Sell price must be higher than cost price'
            })
        
        return data


class InventoryItemStockSerializer(serializers.ModelSerializer):
    """Serializer for items with stock information"""
    total_stock = serializers.SerializerMethodField()
    
    class Meta:
        model = InventoryItem
        fields = [
            'id', 'sku', 'name', 'cost_price', 'sell_price',
            'reorder_quantity', 'status', 'total_stock'
        ]
        read_only_fields = ('id',)
    
    def get_total_stock(self, obj):
        """Calculate total stock across all locations"""
        total = Stock.objects.filter(item=obj).aggregate(
            total=Coalesce(Sum('quantity'), Value(0))
        )['total']
        return total


# =========================
# STOCK SERIALIZERS
# =========================

class StockSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    
    class Meta:
        model = Stock
        fields = [
            'id', 'item', 'item_name', 'item_sku',
            'location', 'location_name', 'quantity'
        ]
        read_only_fields = ('id',)


class StockUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating stock quantity"""
    class Meta:
        model = Stock
        fields = ['quantity']


class StockWithItemSerializer(serializers.ModelSerializer):
    """Serializer for stock with full item details"""
    item = InventoryItemDetailSerializer(read_only=True)
    location = LocationSerializer(read_only=True)
    
    class Meta:
        model = Stock
        fields = ['id', 'item', 'location', 'quantity']
        read_only_fields = ('id',)


# =========================
# BATCH SERIALIZERS
# =========================

class ItemBatchSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    
    class Meta:
        model = ItemBatch
        fields = '__all__'
        read_only_fields = ('id', 'created_date')


# =========================
# PURCHASE SERIALIZERS
# =========================

class PurchaseItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating purchase items"""
    class Meta:
        model = PurchaseItem
        fields = ['item', 'quantity', 'unit_price', 'tax_rate', 'discount_percent', 'shipping_fee', 'status']
        extra_kwargs = {
            'quantity': {'validators': [MinValueValidator(1)]},
            'unit_price': {'min_value': 0},
            'tax_rate': {'min_value': 0, 'max_value': 100},
            'discount_percent': {'min_value': 0, 'max_value': 100},
            'status': {'required': False, 'default': 'draft'}
        }


class PurchaseItemUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating individual purchase items"""
    class Meta:
        model = PurchaseItem
        fields = ['quantity', 'unit_price', 'tax_rate', 'discount_percent', 'shipping_fee', 'status']
        extra_kwargs = {
            'quantity': {'validators': [MinValueValidator(1)]},
            'unit_price': {'min_value': 0},
            'tax_rate': {'min_value': 0, 'max_value': 100},
            'discount_percent': {'min_value': 0, 'max_value': 100},
            'status': {'required': False}
        }


class PurchaseItemSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    total_price = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = PurchaseItem
        fields = [
            'id', 'item', 'item_name', 'item_sku', 'quantity',
            'unit_price', 'tax_rate', 'discount_percent',
            'shipping_fee', 'status', 'status_display', 'received_date',
            'total_price'
        ]
        read_only_fields = ('id', 'received_date')
    
    def get_total_price(self, obj):
        subtotal = obj.quantity * obj.unit_price
        discount = subtotal * (obj.discount_percent / 100)
        tax = (subtotal - discount) * (obj.tax_rate / 100)
        return round(subtotal - discount + tax + obj.shipping_fee, 2)


class PurchaseSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.company_name', read_only=True)
    supplier_full_name = serializers.SerializerMethodField()
    items = PurchaseItemSerializer(many=True, read_only=True)
    total_amount = serializers.SerializerMethodField()
    purchase_status = serializers.SerializerMethodField()  # Overall purchase status based on items
    
    class Meta:
        model = Purchase
        fields = [
            'id', 'purchase_number', 'supplier', 'supplier_name', 'supplier_full_name',
            'purchase_date', 'expected_date', 'purchase_status', 'notes',
            'items', 'total_amount'
        ]
        read_only_fields = ('id', 'purchase_number')
    
    def get_supplier_full_name(self, obj):
        if obj.supplier:
            return f"{obj.supplier.first_name} {obj.supplier.last_name}"
        return ""
    
    def get_purchase_status(self, obj):
        """Calculate overall purchase status based on item statuses"""
        items = obj.items.all()
        if not items:
            return "no_items"
        
        statuses = set(items.values_list('status', flat=True))
        
        if len(statuses) == 1:
            return statuses.pop()
        elif 'received' in statuses and len(statuses) == 2 and 'cancelled' in statuses:
            return 'partially_received'
        elif 'received' in statuses:
            return 'partially_received'
        else:
            return 'mixed'
    
    def get_total_amount(self, obj):
        total = 0
        for item in obj.items.all():
            subtotal = item.quantity * item.unit_price
            discount = subtotal * (item.discount_percent / 100)
            tax = (subtotal - discount) * (item.tax_rate / 100)
            total += subtotal - discount + tax + item.shipping_fee
        return round(total, 2)


class PurchaseCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating purchases with items"""
    items = PurchaseItemCreateSerializer(many=True)
    
    class Meta:
        model = Purchase
        fields = ['supplier', 'purchase_date', 'expected_date', 'notes', 'items']
    
    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        purchase = Purchase.objects.create(**validated_data)
        
        for item_data in items_data:
            PurchaseItem.objects.create(purchase=purchase, **item_data)
        
        return purchase


class PurchaseUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating purchases - supports partial updates"""
    
    class Meta:
        model = Purchase
        fields = ['supplier', 'purchase_date', 'expected_date', 'notes']
    
    @transaction.atomic
    def update(self, instance, validated_data):
        # Update purchase fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        return instance




# =========================
# SALE SERIALIZERS
# =========================

class SaleItemSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    total_price = serializers.SerializerMethodField()
    
    class Meta:
        model = SaleItem
        fields = [
            'id', 'item', 'item_name', 'item_sku', 'quantity',
            'unit_price', 'tax_rate', 'discount_percent',
            'shipping_fee', 'total_price','status'
        ]
        read_only_fields = ('id',)
    
    def get_total_price(self, obj):
        subtotal = obj.quantity * obj.unit_price
        discount = subtotal * (obj.discount_percent / 100)
        tax = (subtotal - discount) * (obj.tax_rate / 100)
        return subtotal - discount + tax + obj.shipping_fee


class SaleItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating sale items"""
    class Meta:
        model = SaleItem
        fields = ['id', 'item', 'quantity', 'unit_price', 'tax_rate', 'discount_percent', 'shipping_fee', 'status']
        extra_kwargs = {
            'id': {'required': False},  # Make id optional for creation
        }

        
class SaleSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.company_name', read_only=True)
    customer_full_name = serializers.SerializerMethodField()
    items = SaleItemSerializer(many=True, read_only=True)
    total_amount = serializers.SerializerMethodField()
    sale_status = serializers.SerializerMethodField()  # Changed from 'status' to 'sale_status'
    
    class Meta:
        model = Sale
        fields = [
            'id', 'sale_number', 'customer', 'customer_name', 'customer_full_name',
            'sale_date', 'ordered_date', 'delivery_date', 'sale_status', 'notes',  # Changed 'status' to 'sale_status'
            'items', 'total_amount'
        ]
        read_only_fields = ('id', 'sale_number')
    
    def get_customer_full_name(self, obj):
        if obj.customer:
            return f"{obj.customer.first_name} {obj.customer.last_name}"
        return ""
    
    def get_sale_status(self, obj):
        """Calculate overall sale status based on item statuses"""
        items = obj.items.all()
        if not items:
            return "no_items"
        
        statuses = set(items.values_list('status', flat=True))
        
        if len(statuses) == 1:
            return statuses.pop()
        elif 'received' in statuses and len(statuses) == 2 and 'cancelled' in statuses:
            return 'partially_received'
        elif 'received' in statuses:
            return 'partially_received'
        else:
            return 'mixed'
    
    def get_total_amount(self, obj):
        total = 0
        for item in obj.items.all():
            subtotal = item.quantity * item.unit_price
            discount = subtotal * (item.discount_percent / 100)
            tax = (subtotal - discount) * (item.tax_rate / 100)
            total += subtotal - discount + tax + item.shipping_fee
        return round(total, 2)


class SaleCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating sales with items"""
    items = SaleItemCreateSerializer(many=True)
    
    class Meta:
        model = Sale
        fields = ['customer', 'sale_date', 'ordered_date', 'delivery_date', 'notes', 'items']
    
    def validate(self, data):
        """Custom validation to ensure all required fields are present"""
        if not data.get('delivery_date'):
            raise serializers.ValidationError({"delivery_date": "Delivery date is required"})
        return data
    
    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        sale = Sale.objects.create(**validated_data)
        
        for item_data in items_data:
            SaleItem.objects.create(sale=sale, **item_data)
        
        return sale
    
    @transaction.atomic
    def update(self, instance, validated_data):
        """Update method to handle nested items"""
        items_data = validated_data.pop('items', None)
        
        # Update sale fields
        instance.customer = validated_data.get('customer', instance.customer)
        instance.sale_date = validated_data.get('sale_date', instance.sale_date)
        instance.ordered_date = validated_data.get('ordered_date', instance.ordered_date)
        instance.delivery_date = validated_data.get('delivery_date', instance.delivery_date)
        instance.notes = validated_data.get('notes', instance.notes)
        instance.save()
        
        if items_data is not None:
            # Get existing items
            existing_items = {item.id: item for item in instance.items.all()}
            
            # Process each item from the request
            for item_data in items_data:
                item_id = item_data.get('id')
                
                if item_id and item_id in existing_items:
                    # Update existing item
                    item = existing_items[item_id]
                    item.quantity = item_data.get('quantity', item.quantity)
                    item.unit_price = item_data.get('unit_price', item.unit_price)
                    item.tax_rate = item_data.get('tax_rate', item.tax_rate)
                    item.discount_percent = item_data.get('discount_percent', item.discount_percent)
                    item.shipping_fee = item_data.get('shipping_fee', item.shipping_fee)
                    item.status = item_data.get('status', item.status)
                    item.save()
                    
                    # Remove from existing_items dict to track which ones are kept
                    del existing_items[item_id]
                else:
                    # Create new item (though this might not be needed for updates)
                    # Remove id if present as it's for new items
                    if 'id' in item_data:
                        del item_data['id']
                    SaleItem.objects.create(sale=instance, **item_data)
            
            # Delete items that were not in the update data
            for item in existing_items.values():
                item.delete()
        
        return instance

class SalesReportSerializer(serializers.Serializer):
    """Serializer for sales reports"""
    period = serializers.CharField()
    total_sales = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_items_sold = serializers.IntegerField()
    top_items = serializers.ListField(child=serializers.DictField())


# =========================
# STOCK ADJUSTMENT SERIALIZERS
# =========================

class StockAdjustmentSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    
    class Meta:
        model = StockAdjustment
        fields = '__all__'
        read_only_fields = ('id', 'created_date')


# =========================
# STOCK TRANSFER SERIALIZERS
# =========================

class StockTransferSerializer(serializers.ModelSerializer):
    from_location_name = serializers.CharField(source='from_location.name', read_only=True)
    to_location_name = serializers.CharField(source='to_location.name', read_only=True)
    
    class Meta:
        model = StockTransfer
        fields = '__all__'
        read_only_fields = ('id', 'created_date', 'transfer_number')


# =========================
# STOCK TRANSACTION SERIALIZERS
# =========================

class StockTransactionSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    item_sku = serializers.CharField(source='item.sku', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    
    class Meta:
        model = StockTransaction
        fields = '__all__'
        read_only_fields = ('id', 'created_date')


# =========================
# DASHBOARD & REPORTING SERIALIZERS
# =========================

class DashboardStatsSerializer(serializers.Serializer):
    """Serializer for dashboard statistics"""
    total_items = serializers.IntegerField()
    total_stock_value = serializers.DecimalField(max_digits=15, decimal_places=2)
    low_stock_items = serializers.IntegerField()
    total_suppliers = serializers.IntegerField()
    total_customers = serializers.IntegerField()
    recent_transactions = StockTransactionSerializer(many=True)


class StockLevelSerializer(serializers.Serializer):
    """Serializer for stock level reporting"""
    item = InventoryItemListSerializer()
    location = LocationSerializer()
    quantity = serializers.IntegerField()
    status = serializers.CharField()
    
    def get_status(self, obj):
        if obj.quantity <= 0:
            return 'out_of_stock'
        elif obj.quantity <= obj.item.reorder_quantity:
            return 'low_stock'
        else:
            return 'in_stock'





# =========================
# VALIDATION SERIALIZERS
# =========================

class StockValidationSerializer(serializers.Serializer):
    """Serializer for stock validation operations"""
    item_id = serializers.IntegerField()
    location_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=0)
    
    def validate(self, data):
        """Check if item and location exist"""
        try:
            InventoryItem.objects.get(id=data['item_id'], status='active')
        except InventoryItem.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive item")
        
        try:
            Location.objects.get(id=data['location_id'], is_active=True)
        except Location.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive location")
        
        return data


class BulkStockUpdateSerializer(serializers.Serializer):
    """Serializer for bulk stock updates"""
    updates = StockValidationSerializer(many=True)
    adjustment_type = serializers.ChoiceField(choices=StockAdjustment.ADJUSTMENT_TYPES)
    reason = serializers.CharField(max_length=500)