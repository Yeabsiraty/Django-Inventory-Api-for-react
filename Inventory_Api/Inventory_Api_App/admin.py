from django.contrib import admin
from django.db.models import Sum
from django.utils.html import format_html
from .models import (
    Location, Supplier, Customer, ItemType, Category, InventoryItem,
    Stock, ItemBatch, Purchase, PurchaseItem, Sale, SaleItem,
    StockAdjustment, StockTransfer, StockTransaction
)


# =========================
# INLINE ADMIN CLASSES
# =========================

class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 1
    fields = ['item', 'quantity', 'unit_price', 'tax_rate', 'discount_percent', 'total_price']
    readonly_fields = ['total_price']
    
    def total_price(self, obj):
        if obj.id:
            subtotal = obj.quantity * obj.unit_price
            discount = subtotal * (obj.discount_percent / 100)
            tax = (subtotal - discount) * (obj.tax_rate / 100)
            total = subtotal - discount + tax + obj.shipping_fee
            return f"${total:.2f}"
        return "-"
    total_price.short_description = "Total"


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 1
    fields = ['item', 'quantity', 'unit_price', 'tax_rate', 'discount_percent', 'total_price']
    readonly_fields = ['total_price']
    
    def total_price(self, obj):
        if obj.id:
            subtotal = obj.quantity * obj.unit_price
            discount = subtotal * (obj.discount_percent / 100)
            tax = (subtotal - discount) * (obj.tax_rate / 100)
            total = subtotal - discount + tax + obj.shipping_fee
            return f"${total:.2f}"
        return "-"
    total_price.short_description = "Total"


# =========================
# FILTER CLASSES
# =========================

class StatusFilter(admin.SimpleListFilter):
    title = 'status'
    parameter_name = 'status'
    
    def lookups(self, request, model_admin):
        return (
            ('active', 'Active'),
            ('inactive', 'Inactive'),
            ('discontinued', 'Discontinued'),
        )
    
    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(status=self.value())
        return queryset


class IsActiveFilter(admin.SimpleListFilter):
    title = 'is active'
    parameter_name = 'is_active'
    
    def lookups(self, request, model_admin):
        return (
            ('yes', 'Yes'),
            ('no', 'No'),
        )
    
    def queryset(self, request, queryset):
        if self.value() == 'yes':
            return queryset.filter(is_active=True)
        elif self.value() == 'no':
            return queryset.filter(is_active=False)
        return queryset


# =========================
# MODEL ADMIN CLASSES
# =========================

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ['name', 'is_active', 'address_preview']
    list_filter = [IsActiveFilter]
    search_fields = ['name', 'address']
    list_per_page = 20
    
    def address_preview(self, obj):
        if obj.address:
            return obj.address[:50] + "..." if len(obj.address) > 50 else obj.address
        return "-"
    address_preview.short_description = "Address"


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'full_name', 'email', 'phone_numbers', 'country', 'city', 'is_active']
    list_filter = [IsActiveFilter, 'country', 'city']
    search_fields = ['first_name', 'last_name', 'company_name', 'email']
    list_per_page = 20
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    full_name.short_description = "Full Name"
    
    def phone_numbers(self, obj):
        return f"W: {obj.work_phone}, M: {obj.mobile_phone}"
    phone_numbers.short_description = "Phone Numbers"


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'full_name', 'email', 'phone_numbers', 'country', 'city', 'is_active']
    list_filter = [IsActiveFilter, 'country', 'city']
    search_fields = ['first_name', 'last_name', 'company_name', 'email']
    list_per_page = 20
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    full_name.short_description = "Full Name"
    
    def phone_numbers(self, obj):
        return f"W: {obj.work_phone}, M: {obj.mobile_phone}"
    phone_numbers.short_description = "Phone Numbers"


@admin.register(ItemType)
class ItemTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'description_preview']
    search_fields = ['name']
    list_per_page = 20
    
    def description_preview(self, obj):
        if obj.description:
            return obj.description[:50] + "..." if len(obj.description) > 50 else obj.description
        return "-"
    description_preview.short_description = "Description"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'item_type', 'description_preview']
    list_filter = ['item_type']
    search_fields = ['name']
    list_per_page = 20
    
    def description_preview(self, obj):
        if obj.description:
            return obj.description[:50] + "..." if len(obj.description) > 50 else obj.description
        return "-"
    description_preview.short_description = "Description"


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ['sku', 'name', 'item_type', 'category', 'cost_price', 'sell_price', 'status', 'stock_count']
    list_filter = [StatusFilter, 'item_type', 'category']
    search_fields = ['sku', 'name', 'description']
    list_select_related = ['item_type', 'category']
    list_per_page = 20
    
    def stock_count(self, obj):
        total = Stock.objects.filter(item=obj).aggregate(total=Sum('quantity'))['total'] or 0
        return total
    stock_count.short_description = "Total Stock"


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ['item', 'location', 'quantity', 'stock_status']
    list_filter = ['location', 'item__category', 'item__item_type']
    search_fields = ['item__sku', 'item__name', 'location__name']
    list_select_related = ['item', 'location']
    list_per_page = 20
    
    def stock_status(self, obj):
        if obj.quantity <= 0:
            return format_html('<span style="color: red;">Out of Stock</span>')
        elif obj.quantity <= obj.item.reorder_quantity:
            return format_html('<span style="color: orange;">Low Stock</span>')
        else:
            return format_html('<span style="color: green;">In Stock</span>')
    stock_status.short_description = "Status"


@admin.register(ItemBatch)
class ItemBatchAdmin(admin.ModelAdmin):
    list_display = ['item', 'batch_number', 'quantity', 'expiry_date', 'days_until_expiry']
    list_filter = ['item', 'expiry_date']
    search_fields = ['batch_number', 'item__sku', 'item__name']
    list_select_related = ['item']
    list_per_page = 20
    
    def days_until_expiry(self, obj):
        if obj.expiry_date:
            from django.utils import timezone
            days = (obj.expiry_date - timezone.now().date()).days
            if days < 0:
                return format_html('<span style="color: red;">Expired ({0} days ago)</span>', abs(days))
            elif days <= 30:
                return format_html('<span style="color: orange;">{0} days</span>', days)
            else:
                return format_html('<span style="color: green;">{0} days</span>', days)
        return "No expiry"
    days_until_expiry.short_description = "Days to Expiry"

@admin.register(PurchaseItem)
class PurchaseItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'purchase', 'item', 'quantity', 'unit_price', 'status', 'received_date']
    list_filter = ['status', 'received_date']
    search_fields = ['purchase__purchase_number', 'item__sku', 'item__name']
    list_select_related = ['purchase', 'item']
    list_per_page = 20
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('purchase', 'item')




@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['purchase_number', 'supplier', 'purchase_date', 'expected_date', 'purchase_status', 'total_amount']
    list_filter = ['purchase_date', 'supplier']
    search_fields = ['purchase_number', 'supplier__company_name', 'notes']
    inlines = [PurchaseItemInline]
    list_select_related = ['supplier']
    list_per_page = 20
    
    def purchase_status(self, obj):
        """Calculate overall purchase status based on items"""
        items = obj.items.all()
        if not items:
            return format_html('<span style="color: gray;">No Items</span>')
        
        statuses = set(items.values_list('status', flat=True))
        
        if len(statuses) == 1:
            status = statuses.pop()
            if status == 'draft':
                return format_html('<span style="color: gray;">Draft</span>')
            elif status == 'ordered':
                return format_html('<span style="color: blue;">Ordered</span>')
            elif status == 'received':
                return format_html('<span style="color: green;">Received</span>')
            elif status == 'cancelled':
                return format_html('<span style="color: red;">Cancelled</span>')
        elif 'received' in statuses:
            return format_html('<span style="color: orange;">Partially Received</span>')
        else:
            return format_html('<span style="color: purple;">Mixed</span>')
    
    purchase_status.short_description = "Status"
    
    def total_amount(self, obj):
        total = 0
        for item in obj.items.all():
            subtotal = item.quantity * item.unit_price
            discount = subtotal * (item.discount_percent / 100)
            tax = (subtotal - discount) * (item.tax_rate / 100)
            total += subtotal - discount + tax + item.shipping_fee
        return f"${total:.2f}"
    total_amount.short_description = "Total Amount"
    
    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('items')

@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ['sale_number', 'customer', 'sale_date', 'ordered_date', 'total_amount']
    list_filter = [ 'customer', 'sale_date']
    search_fields = ['sale_number', 'customer__company_name', 'notes']
    inlines = [SaleItemInline]
    list_select_related = ['customer']
    list_per_page = 20
    
    def total_amount(self, obj):
        total = 0
        for item in obj.items.all():
            subtotal = item.quantity * item.unit_price
            discount = subtotal * (item.discount_percent / 100)
            tax = (subtotal - discount) * (item.tax_rate / 100)
            total += subtotal - discount + tax + item.shipping_fee
        return f"${total:.2f}"
    total_amount.short_description = "Total Amount"


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ['item', 'location', 'adjustment_type', 'quantity', 'reason_preview', 'created_date']
    list_filter = ['adjustment_type', 'location', 'created_date']
    search_fields = ['item__sku', 'item__name', 'reason']
    list_select_related = ['item', 'location']
    list_per_page = 20
    readonly_fields = ['created_date']
    
    def reason_preview(self, obj):
        if obj.reason:
            return obj.reason[:50] + "..." if len(obj.reason) > 50 else obj.reason
        return "-"
    reason_preview.short_description = "Reason"


@admin.register(StockTransfer)
class StockTransferAdmin(admin.ModelAdmin):
    list_display = ['transfer_number', 'from_location', 'to_location', 'status', 'created_date']
    list_filter = ['status', 'from_location', 'to_location']
    search_fields = ['transfer_number']
    list_select_related = ['from_location', 'to_location']
    list_per_page = 20
    readonly_fields = ['created_date']


@admin.register(StockTransaction)
class StockTransactionAdmin(admin.ModelAdmin):
    list_display = ['item', 'location', 'transaction_type', 'quantity', 'reference', 'created_date']
    list_filter = ['transaction_type', 'location', 'created_date']
    search_fields = ['item__sku', 'item__name', 'reference', 'notes']
    list_select_related = ['item', 'location']
    list_per_page = 20
    readonly_fields = ['created_date']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


# =========================
# ADMIN SITE CONFIGURATION
# =========================

admin.site.site_header = "Inventory Management System"
admin.site.site_title = "Inventory Management"
admin.site.index_title = "Welcome to Inventory Management System"