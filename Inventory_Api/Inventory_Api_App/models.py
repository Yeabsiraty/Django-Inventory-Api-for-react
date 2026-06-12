from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone


# =========================
# CORE MASTER DATA
# =========================

class Location(models.Model):
    name = models.CharField(max_length=50, db_index=True)  
    address = models.TextField(max_length=500, null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)  
    description = models.TextField(max_length=200, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['is_active', 'name']),  # Composite: Active locations by name
        ]

    def __str__(self):
        return self.name


class Supplier(models.Model):
    first_name = models.CharField(max_length=30, db_index=True)  
    last_name = models.CharField(max_length=30, db_index=True)  
    company_name = models.CharField(max_length=50, null=True, blank=True, db_index=True)  
    work_phone = models.CharField(max_length=20)
    mobile_phone = models.CharField(max_length=20)
    email = models.EmailField(max_length=100, null=True, blank=True, db_index=True)  
    country = models.CharField(max_length=50, db_index=True)  
    city = models.CharField(max_length=50, db_index=True)  
    is_active = models.BooleanField(default=True, db_index=True)  
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  
    description = models.TextField(max_length=500, null=True, blank=True)

    class Meta:
        unique_together = ('first_name', 'last_name')
        indexes = [
            # Composite: Active suppliers sorted by creation date (common in dashboards)
            models.Index(fields=['is_active', '-created_date']),
            # Composite: Location-based filtering
            models.Index(fields=['country', 'city', 'company_name']),
            # Composite: Quick name search
            models.Index(fields=['first_name', 'last_name']),
        ]

    def __str__(self):
        return self.company_name or f"{self.first_name} {self.last_name}"


class Customer(models.Model):
    first_name = models.CharField(max_length=30, db_index=True)  
    last_name = models.CharField(max_length=30, db_index=True)  
    company_name = models.CharField(max_length=50, null=True, blank=True, db_index=True)  
    work_phone = models.CharField(max_length=20)
    mobile_phone = models.CharField(max_length=20)
    email = models.EmailField(max_length=100, null=True, blank=True, db_index=True)  
    country = models.CharField(max_length=50, db_index=True)  
    city = models.CharField(max_length=50, db_index=True)  
    is_active = models.BooleanField(default=True, db_index=True)  
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  
    description = models.TextField(max_length=500, null=True, blank=True)

    class Meta:
        unique_together = ('first_name', 'last_name')
        indexes = [
            # Composite: Active customers sorted by creation date
            models.Index(fields=['is_active', '-created_date']),
            # Composite: Location-based filtering
            models.Index(fields=['country', 'city', 'company_name']),
            # Composite: Quick name search
            models.Index(fields=['first_name', 'last_name']),
            # Composite: For sales reports by location
            models.Index(fields=['country', 'is_active']),
        ]

    def __str__(self):
        return self.company_name or f"{self.first_name} {self.last_name}"


# =========================
# ITEM STRUCTURE
# =========================

class ItemType(models.Model):
    name = models.CharField(max_length=50, unique=True, db_index=True)  
    description = models.TextField(max_length=200, null=True, blank=True)

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=50, db_index=True)  
    item_type = models.ForeignKey(ItemType, on_delete=models.CASCADE, related_name='categories')
    description = models.TextField(max_length=200, null=True, blank=True)

    class Meta:
        indexes = [
            # Composite: Filter categories by item type (common in UI dropdowns)
            models.Index(fields=['item_type', 'name']),
        ]
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


# =========================
# INVENTORY ITEM (Most queries happen here - need comprehensive indexing)
# =========================

class InventoryItem(models.Model):
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('discontinued', 'Discontinued'),
    )

    sku = models.CharField(max_length=30, unique=True, db_index=True)  
    name = models.CharField(max_length=100, db_index=True)  
    item_type = models.ForeignKey(ItemType, on_delete=models.SET_NULL, null=True, db_index=True)  
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, db_index=True)  
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, db_index=True)  
    sell_price = models.DecimalField(max_digits=10, decimal_places=2, db_index=True)  
    quantity = models.IntegerField(default=0)
    reorder_quantity = models.IntegerField(default=5, validators=[MinValueValidator(1)])
    unit_of_measure = models.CharField(max_length=20, default='pcs')
    weight = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    dimensions = models.CharField(max_length=50, null=True, blank=True)
    photo = models.ImageField(upload_to='items/', null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', db_index=True)  
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  
    last_updated = models.DateTimeField(auto_now=True, db_index=True)  
    description = models.TextField(max_length=500, null=True, blank=True)

    class Meta:
        indexes = [
            # CRITICAL: Composite for main item listing (status + date sort)
            models.Index(fields=['status', '-created_date']),
            
            # CRITICAL: Composite for category browsing
            models.Index(fields=['item_type', 'category', 'status']),
            
            # CRITICAL: Composite for search by name with status filter
            models.Index(fields=['name', 'status']),
            
            # IMPORTANT: Composite for price-based filtering
            models.Index(fields=['status', 'sell_price']),
            
            # IMPORTANT: For low stock alerts (status + reorder check)
            models.Index(fields=['status', 'reorder_quantity']),
            
            # IMPORTANT: For SKU prefix searches (partial matches)
            models.Index(fields=['sku', 'status']),
            
            # REPORTING: Date-based inventory analysis
            models.Index(fields=['created_date', 'status']),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"


# =========================
# PER-LOCATION STOCK (ESSENTIAL) - High frequency queries!
# =========================

class Stock(models.Model):
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)  
    location = models.ForeignKey(Location, on_delete=models.CASCADE, db_index=True)  
    quantity = models.IntegerField(default=0, db_index=True)  

    class Meta:
        unique_together = ('item', 'location')
        indexes = [
            # CRITICAL: Primary stock lookup (item+location)
            models.Index(fields=['item', 'location']),
            
            # CRITICAL: Reverse lookup (location+item)
            models.Index(fields=['location', 'item']),
            
            # IMPORTANT: Find all low stock items across locations
            models.Index(fields=['quantity', 'location']),
            
            # IMPORTANT: Location-based stock summary
            models.Index(fields=['location', 'quantity']),
        ]

    def __str__(self):
        return f"{self.item} - {self.location} ({self.quantity})"


# =========================
# BATCH / LOT TRACKING
# =========================

class ItemBatch(models.Model):
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)
    batch_number = models.CharField(max_length=50, db_index=True)  
    quantity = models.IntegerField()
    expiry_date = models.DateField(null=True, blank=True, db_index=True)  
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  

    class Meta:
        indexes = [
            # CRITICAL: Find batches by item
            models.Index(fields=['item', 'expiry_date']),
            
            # IMPORTANT: Expiry management (find soon-to-expire)
            models.Index(fields=['expiry_date', 'item']),
            
            # IMPORTANT: Batch search with item context
            models.Index(fields=['batch_number', 'item']),
        ]

    def __str__(self):
        return f"{self.item} - Batch {self.batch_number}"


# =========================
# PURCHASE FLOW
# =========================

class Purchase(models.Model):
    purchase_number = models.CharField(max_length=50, unique=True, db_index=True)  
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, db_index=True)
    purchase_date = models.DateField(default=timezone.now, db_index=True)  
    expected_date = models.DateField(db_index=True)  
    notes = models.TextField(null=True, blank=True)
    
    # Remove status from Purchase model

    class Meta:
        indexes = [
            # Main purchase listing
            models.Index(fields=['-purchase_date']),
            
            # Supplier purchase history
            models.Index(fields=['supplier', '-purchase_date']),
            
            # Expected deliveries dashboard
            models.Index(fields=['expected_date']),
            
            # Date range reporting
            models.Index(fields=['purchase_date', 'supplier']),
        ]

    def __str__(self):
        return self.purchase_number


class PurchaseItem(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('ordered', 'Ordered'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled')
    ]
    
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name='items', db_index=True)
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', db_index=True)
    received_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [
            # Find all items in a purchase
            models.Index(fields=['purchase', 'item']),
            
            # Item purchase history
            models.Index(fields=['item', '-purchase']),
            
            # Status-based filtering
            models.Index(fields=['status', 'purchase']),
            
            # For received date reporting
            models.Index(fields=['received_date']),
            
            # For cost analysis
            models.Index(fields=['item', 'unit_price']),
        ]

    def __str__(self):
        return f"{self.purchase.purchase_number} - {self.item.name}"

    def save(self, *args, **kwargs):
        # If status changes to received, set received_date
        if self.status == 'received' and not self.received_date:
            self.received_date = timezone.now().date()
        super().save(*args, **kwargs)




# =========================
# SALES FLOW
# =========================

class Sale(models.Model):
    sale_number = models.CharField(max_length=50, unique=True, db_index=True)  
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, db_index=True)
    sale_date = models.DateField(default=timezone.now, db_index=True)  
    ordered_date = models.DateField(default=timezone.now, db_index=True)  
    delivery_date = models.DateField(db_index=True)  
    notes = models.TextField(null=True, blank=True)

    class Meta:
        indexes = [
            # CRITICAL: Main sales listing (status + date)
            models.Index(fields=[ '-sale_date']),
            
            # CRITICAL: Customer sales history
            models.Index(fields=['customer', '-sale_date']),
            
            # IMPORTANT: Recent orders for fulfillment
            models.Index(fields=['ordered_date']),
            
            
            # COMPOSITE: For sales dashboard
            models.Index(fields=['sale_date', 'customer']),
        ]

    def __str__(self):
        return self.sale_number


class SaleItem(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('ordered', 'Ordered'),
        ('sold', 'Sold'),
        ('cancelled', 'Cancelled')
    ]
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items', db_index=True)
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', db_index=True)
    received_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [
            # CRITICAL: Find all items in a sale
            models.Index(fields=['sale', 'item']),
            
            # IMPORTANT: Item sales history
            models.Index(fields=['item', '-sale']),  # Note: Can't index reverse ForeignKey directly
            
            # IMPORTANT: For sales analysis
            models.Index(fields=['item', 'unit_price']),
        ]

    def __str__(self):
        return f"{self.sale} - {self.item}"


# =========================
# STOCK ADJUSTMENTS
# =========================

class StockAdjustment(models.Model):
    ADJUSTMENT_TYPES = (
        ('add', 'Add'),
        ('remove', 'Remove'),
        ('correction', 'Correction'),
        ('damage', 'Damaged'),
    )

    adjustment_type = models.CharField(max_length=20, choices=ADJUSTMENT_TYPES, db_index=True)  
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)
    location = models.ForeignKey(Location, on_delete=models.CASCADE, db_index=True)
    quantity = models.IntegerField()
    reason = models.TextField()
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  

    class Meta:
        indexes = [
            # CRITICAL: Recent adjustments
            models.Index(fields=['-created_date', 'adjustment_type']),
            
            # IMPORTANT: Item adjustment history
            models.Index(fields=['item', '-created_date']),
            
            # IMPORTANT: Location-based adjustments
            models.Index(fields=['location', '-created_date']),
            
            # IMPORTANT: Type-based reporting
            models.Index(fields=['adjustment_type', 'created_date']),
        ]

    def __str__(self):
        return f"{self.adjustment_type} - {self.item}"


# =========================
# STOCK TRANSFER
# =========================

class StockTransfer(models.Model):
    transfer_number = models.CharField(max_length=50, unique=True, db_index=True)  
    from_location = models.ForeignKey(Location, related_name='transfer_from', on_delete=models.CASCADE, db_index=True)
    to_location = models.ForeignKey(Location, related_name='transfer_to', on_delete=models.CASCADE, db_index=True)
    status = models.CharField(max_length=20, choices=[
        ('draft', 'Draft'),
        ('in_transit', 'In Transit'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], db_index=True)  
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  

    class Meta:
        indexes = [
            # CRITICAL: Main transfer listing
            models.Index(fields=['status', '-created_date']),
            
            # IMPORTANT: Location-based transfers
            models.Index(fields=['from_location', '-created_date']),
            models.Index(fields=['to_location', '-created_date']),
            
            # IMPORTANT: Recent transfers between locations
            models.Index(fields=['from_location', 'to_location', '-created_date']),
        ]

    def __str__(self):
        return self.transfer_number


# =========================
# STOCK TRANSACTION LOG (Audit trail - heavy reporting queries)
# =========================

class StockTransaction(models.Model):
    TRANSACTION_TYPES = (
        ('purchase', 'Purchase'),
        ('sale', 'Sale'),
        ('adjustment', 'Adjustment'),
        ('transfer', 'Transfer'),
    )

    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, db_index=True)  
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, db_index=True)
    location = models.ForeignKey(Location, on_delete=models.CASCADE, db_index=True)
    quantity = models.IntegerField(db_index=True)  
    reference = models.CharField(max_length=100, null=True, blank=True, db_index=True)  
    notes = models.TextField(null=True, blank=True)
    created_date = models.DateTimeField(auto_now_add=True, db_index=True)  

    class Meta:
        indexes = [
            # CRITICAL: Item transaction history (most common query)
            models.Index(fields=['item', '-created_date']),
            
            # CRITICAL: Location transaction history
            models.Index(fields=['location', '-created_date']),
            
            # IMPORTANT: Type-based transaction reporting
            models.Index(fields=['transaction_type', '-created_date']),
            
            # IMPORTANT: Item+location combined history
            models.Index(fields=['item', 'location', '-created_date']),
            
            # IMPORTANT: Date range reporting
            models.Index(fields=['created_date', 'transaction_type']),
            
            # IMPORTANT: For stock movement analysis
            models.Index(fields=['item', 'transaction_type', 'created_date']),
            
            # COMPOSITE: Comprehensive audit queries
            models.Index(fields=['item', 'location', 'transaction_type', '-created_date']),
        ]

    def __str__(self):
        return f"{self.transaction_type} - {self.item} - {self.quantity}"