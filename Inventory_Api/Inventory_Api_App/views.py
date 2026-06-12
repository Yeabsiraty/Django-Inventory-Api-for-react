from django.db.models import Q, Sum, F, Value, Count, Avg
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.utils import timezone
from datetime import timedelta, datetime
from rest_framework import viewsets, generics, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
import logging

from .models import (
    Location, Supplier, Customer, ItemType, Category, InventoryItem,
    Stock, ItemBatch, Purchase, PurchaseItem, Sale, SaleItem,
    StockAdjustment, StockTransfer, StockTransaction
)
from .serializers import *

logger = logging.getLogger(__name__)


# =========================
# CUSTOM PAGINATION
# =========================

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class LargeResultsSetPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200


# =========================
# DASHBOARD VIEWS
# =========================


class DashboardView(APIView):
    """Dashboard with comprehensive statistics"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            # Total items count (ALL items regardless of status)
            total_items = InventoryItem.objects.count()
            
            # Inventory value (ACTIVE items only, sum of cost_price * quantity)
            # Get all active items and sum their cost_price * quantity
            active_items = InventoryItem.objects.filter(status='active')
            total_stock_value = 0
            for item in active_items:
                total_stock_value += item.cost_price * item.quantity
            
            # Items in stock (ACTIVE items with quantity > 0)
            items_in_stock = InventoryItem.objects.filter(
                status='active',
                quantity__gt=0
            ).count()
            
            # Low stock items (ACTIVE items with quantity > 0 AND quantity < reorder_quantity)
            low_stock_items = InventoryItem.objects.filter(
                status='active',
                quantity__gte=0,
                quantity__lt=F('reorder_quantity')
            ).count()
            
            # Out of stock items (ACTIVE items with quantity = 0)
            out_of_stock_items = InventoryItem.objects.filter(
                status='active',
                quantity=0
            ).count()
            
            # Items about to expire
            thirty_days_from_now = timezone.now().date() + timedelta(days=30)
            expire_near_items = ItemBatch.objects.filter(
                expiry_date__isnull=False,
                expiry_date__lte=thirty_days_from_now,
                expiry_date__gte=timezone.now().date()
            ).values('item').distinct().count()
            
            # Recent transactions
            recent_transactions = StockTransaction.objects.select_related(
                'item', 'location'
            ).order_by('-created_date')[:10]
            
            # Recent purchases to be shipped (PurchaseItems with status 'ordered')
            to_be_shipped = PurchaseItem.objects.filter(status='ordered').count()
            
            # Recent sales to be delivered (SaleItems with status 'ordered')
            to_be_delivered = SaleItem.objects.filter(status='ordered').count()
            
            # Total sales value (sum of all SaleItems)
            total_sales_value = SaleItem.objects.aggregate(
                total=Sum(F('quantity') * F('unit_price'))
            )['total'] or 0
            
            # Total customers
            total_customers = Customer.objects.filter(is_active=True).count()
            
            # Total suppliers
            total_suppliers = Supplier.objects.filter(is_active=True).count()
            
            # Top selling items (ACTIVE items only)
            thirty_days_ago = timezone.now() - timedelta(days=30)
            top_selling_items = SaleItem.objects.filter(
                sale__sale_date__gte=thirty_days_ago,
                status__in=['ordered', 'sold'],
                item__status='active'  # Only active items
            ).values('item__name', 'item__sku').annotate(
                total_sold=Sum('quantity'),
                revenue=Sum(F('quantity') * F('unit_price'))
            ).order_by('-total_sold')[:10]
            
            # Get all active items with their quantities for pie chart
            active_items_for_pie = InventoryItem.objects.filter(
                status='active',
                quantity__gt=0  # Only items with quantity >= 1
            ).values('name', 'quantity').order_by('-quantity')
            
            dashboard_data = {
                'total_items': total_items,
                'total_stock_value': total_stock_value,
                'items_in_stock': items_in_stock,
                'pending_receivables': 0,  # Placeholder
                'low_stock_items': low_stock_items,
                'out_of_stock_items': out_of_stock_items,
                'expire_near_items': expire_near_items,
                'to_be_shipped': to_be_shipped,
                'to_be_delivered': to_be_delivered,
                'total_sales_value': total_sales_value,
                'total_customers': total_customers,
                'total_suppliers': total_suppliers,
                'recent_transactions': [],  # You can implement serializer later
                'top_selling_items': list(top_selling_items),
                'active_items_quantity': list(active_items_for_pie),  # For pie chart
            }
            
            return Response(dashboard_data)
            
        except Exception as e:
            logger.error(f"Error fetching dashboard data: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DashboardChartDataView(APIView):
    """API for chart data in dashboard"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            # Sales trend (last 12 months) - based on SaleItem
            twelve_months_ago = timezone.now() - timedelta(days=365)
            
            sales_trend = SaleItem.objects.filter(
                sale__sale_date__gte=twelve_months_ago,
                status__in=['ordered', 'sold']
            ).annotate(
                month=TruncMonth('sale__sale_date')
            ).values('month').annotate(
                total_sales=Sum(F('quantity') * F('unit_price')),
                count=Count('sale', distinct=True)
            ).order_by('month')
            
            # Stock value by category (ACTIVE items only)
            stock_by_category = InventoryItem.objects.filter(
                status='active',
                quantity__gt=0
            ).values('category__name').annotate(
                total_value=Sum(F('quantity') * F('cost_price')),
                total_items=Count('id')
            ).order_by('-total_value')
            
            # Top 10 items by stock value (ACTIVE items only)
            top_items_by_value = InventoryItem.objects.filter(
                status='active',
                quantity__gt=0
            ).values('name', 'sku').annotate(
                total_value=Sum(F('quantity') * F('cost_price')),
                total_quantity=Sum('quantity')
            ).order_by('-total_value')[:10]
            
            # Top 10 items by sales (ACTIVE items only)
            thirty_days_ago = timezone.now() - timedelta(days=30)
            top_items_by_sales = SaleItem.objects.filter(
                sale__sale_date__gte=thirty_days_ago,
                item__status='active'
            ).values('item__name', 'item__sku').annotate(
                total_sold=Sum('quantity'),
                total_revenue=Sum(F('quantity') * F('unit_price'))
            ).order_by('-total_sold')[:10]
            
            # Get active items with quantity for pie chart
            active_items_for_pie = InventoryItem.objects.filter(
                status='active',
                quantity__gt=0
            ).values('name', 'quantity').order_by('-quantity')[:10]  # Limit to top 10 for readability
            
            chart_data = {
                'sales_trend': list(sales_trend),
                'stock_by_category': list(stock_by_category),
                'top_items_by_value': list(top_items_by_value),
                'top_items_by_sales': list(top_items_by_sales),
                'active_items_quantity': list(active_items_for_pie),
            }
            
            return Response(chart_data)
            
        except Exception as e:
            logger.error(f"Error fetching chart data: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



# =========================
# INVENTORY MANAGEMENT VIEWS
# =========================

class InventoryItemViewSet(viewsets.ModelViewSet):
    """CRUD for inventory items with advanced search"""
    queryset = InventoryItem.objects.select_related('item_type', 'category').all()
    serializer_class = InventoryItemDetailSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'item_type', 'category']
    search_fields = ['sku', 'name', 'description']
    ordering_fields = ['name', 'sku', 'sell_price', 'cost_price', 'created_date']
    ordering = ['name']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return InventoryItemListSerializer
        return InventoryItemDetailSerializer
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """Advanced search endpoint"""
        search_term = request.query_params.get('q', '')
        
        if not search_term:
            return Response([])
        
        # Search by multiple fields
        queryset = self.get_queryset().filter(
            Q(sku__icontains=search_term) |
            Q(name__icontains=search_term) |
            Q(description__icontains=search_term)
        )
        
        # If search term looks like a number, also search by ID
        if search_term.isdigit():
            queryset = queryset | self.get_queryset().filter(id=int(search_term))
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def stock_levels(self, request, pk=None):
        """Get stock levels for a specific item across all locations"""
        item = self.get_object()
        stocks = Stock.objects.filter(item=item).select_related('location')
        serializer = StockSerializer(stocks, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def transaction_history(self, request, pk=None):
        """Get transaction history for an item"""
        item = self.get_object()
        transactions = StockTransaction.objects.filter(item=item).select_related(
            'location'
        ).order_by('-created_date')[:100]
        serializer = StockTransactionSerializer(transactions, many=True)
        return Response(serializer.data)


class ItemTypeViewSet(viewsets.ModelViewSet):
    """CRUD for item types"""
    queryset = ItemType.objects.all()
    serializer_class = ItemTypeSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']
    
    @action(detail=True, methods=['get'])
    def categories(self, request, pk=None):
        """Get categories for a specific item type"""
        item_type = self.get_object()
        categories = Category.objects.filter(item_type=item_type)
        serializer = CategorySerializer(categories, many=True)
        return Response(serializer.data)


class CategoryViewSet(viewsets.ModelViewSet):
    """CRUD for categories"""
    queryset = Category.objects.select_related('item_type').all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['item_type']
    search_fields = ['name']
    
    

    @action(detail=True, methods=['get'])
    def items(self, request, pk=None):
        """Get items in a specific category"""
        category = self.get_object()
        items = InventoryItem.objects.filter(category=category, status='active')
        serializer = InventoryItemListSerializer(items, many=True)
        return Response(serializer.data)


class StockViewSet(viewsets.ModelViewSet):
    """CRUD for stock management"""
    queryset = Stock.objects.select_related('item', 'location').all()
    serializer_class = StockSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['item', 'location']
    
    @action(detail=False, methods=['get'])
    def low_stock(self, request):
        """Get all low stock items"""
        low_stock = self.get_queryset().filter(
            quantity__gte=0,
            quantity__lte=F('item__reorder_quantity')
        )
        serializer = StockWithItemSerializer(low_stock, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def out_of_stock(self, request):
        """Get all out of stock items"""
        out_of_stock = self.get_queryset().filter(quantity=0)
        serializer = StockWithItemSerializer(out_of_stock, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def bulk_update(self, request):
        """Bulk update stock quantities"""
        serializer = BulkStockUpdateSerializer(data=request.data)
        if serializer.is_valid():
            updates = serializer.validated_data['updates']
            adjustment_type = serializer.validated_data['adjustment_type']
            reason = serializer.validated_data['reason']
            
            results = []
            for update in updates:
                try:
                    stock, created = Stock.objects.get_or_create(
                        item_id=update['item_id'],
                        location_id=update['location_id'],
                        defaults={'quantity': update['quantity']}
                    )
                    
                    if not created:
                        if adjustment_type == 'add':
                            stock.quantity += update['quantity']
                        elif adjustment_type == 'remove':
                            stock.quantity = max(0, stock.quantity - update['quantity'])
                        elif adjustment_type == 'correction':
                            stock.quantity = update['quantity']
                        stock.save()
                    
                    # Create adjustment record
                    StockAdjustment.objects.create(
                        adjustment_type=adjustment_type,
                        item_id=update['item_id'],
                        location_id=update['location_id'],
                        quantity=update['quantity'],
                        reason=reason
                    )
                    
                    results.append({
                        'item_id': update['item_id'],
                        'location_id': update['location_id'],
                        'new_quantity': stock.quantity,
                        'success': True
                    })
                    
                except Exception as e:
                    results.append({
                        'item_id': update['item_id'],
                        'location_id': update['location_id'],
                        'error': str(e),
                        'success': False
                    })
            
            return Response({'results': results})
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ItemBatchViewSet(viewsets.ModelViewSet):
    """CRUD for item batches/lots"""
    queryset = ItemBatch.objects.select_related('item').all()
    serializer_class = ItemBatchSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['item', 'expiry_date']
    
    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        """Get batches expiring soon (within 30 days)"""
        thirty_days_from_now = timezone.now().date() + timedelta(days=30)
        expiring = self.get_queryset().filter(
            expiry_date__isnull=False,
            expiry_date__lte=thirty_days_from_now,
            expiry_date__gte=timezone.now().date()
        ).order_by('expiry_date')
        
        serializer = self.get_serializer(expiring, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def expired(self, request):
        """Get expired batches"""
        expired = self.get_queryset().filter(
            expiry_date__isnull=False,
            expiry_date__lt=timezone.now().date()
        ).order_by('expiry_date')
        
        serializer = self.get_serializer(expired, many=True)
        return Response(serializer.data)


# =========================
# CUSTOMER & SUPPLIER VIEWS
# =========================

class SupplierViewSet(viewsets.ModelViewSet):
    """CRUD for suppliers"""
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_active', 'country', 'city']
    search_fields = ['first_name', 'last_name', 'company_name', 'email']
    
    @action(detail=True, methods=['get'])
    def purchases(self, request, pk=None):
        """Get all purchases from a supplier"""
        supplier = self.get_object()
        purchases = Purchase.objects.filter(supplier=supplier).order_by('-purchase_date')
        serializer = PurchaseSerializer(purchases, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def purchase_summary(self, request, pk=None):
        """Get purchase summary for a supplier"""
        supplier = self.get_object()
        
        total_purchases = Purchase.objects.filter(supplier=supplier).count()
        total_spent = Purchase.objects.filter(
            supplier=supplier,
            status='received'
        ).aggregate(
            total=Sum('items__quantity' * 'items__unit_price')
        )['total'] or 0
        
        pending_purchases = Purchase.objects.filter(
            supplier=supplier,
            status__in=['draft', 'ordered']
        ).count()
        
        return Response({
            'total_purchases': total_purchases,
            'total_spent': total_spent,
            'pending_purchases': pending_purchases,
        })


class CustomerViewSet(viewsets.ModelViewSet):
    """CRUD for customers"""
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_active', 'country', 'city']
    search_fields = ['first_name', 'last_name', 'company_name', 'email']
    
    @action(detail=True, methods=['get'])
    def sales(self, request, pk=None):
        """Get all sales to a customer"""
        customer = self.get_object()
        sales = Sale.objects.filter(customer=customer).order_by('-sale_date')
        serializer = SaleSerializer(sales, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def sales_summary(self, request, pk=None):
        """Get sales summary for a customer"""
        customer = self.get_object()
        
        total_sales = Sale.objects.filter(customer=customer).count()
        total_spent = Sale.objects.filter(
            customer=customer,
            status='confirmed'
        ).aggregate(
            total=Sum('items__quantity' * 'items__unit_price')
        )['total'] or 0
        
        pending_orders = Sale.objects.filter(
            customer=customer,
            status__in=['draft', 'ordered']
        ).count()
        
        return Response({
            'total_sales': total_sales,
            'total_spent': total_spent,
            'pending_orders': pending_orders,
        })


# =========================
# PURCHASE MANAGEMENT VIEWS
# =========================

class PurchaseViewSet(viewsets.ModelViewSet):
    """CRUD for purchase orders - with item-level status"""
    queryset = Purchase.objects.select_related('supplier').prefetch_related('items__item').all()
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter, filters.SearchFilter]
    filterset_fields = ['supplier']  # Removed status filter from purchase level
    search_fields = ['purchase_number', 'supplier__company_name', 'supplier__first_name', 'supplier__last_name']
    ordering_fields = ['purchase_date', 'expected_date']
    ordering = ['-purchase_date']
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter by item status if provided
        item_status = self.request.query_params.get('status', None)
        if item_status:
            queryset = queryset.filter(items__status=item_status).distinct()
        
        return queryset
    
    def get_serializer_class(self):
        if self.action == 'create':
            return PurchaseCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return PurchaseUpdateSerializer
        return PurchaseSerializer
    
    @transaction.atomic
    def perform_create(self, serializer):
        """Generate purchase number and create purchase"""
        # Generate purchase number
        today = timezone.now().date()
        year = today.strftime('%Y')
        month = today.strftime('%m')
        
        # Get last purchase number for today
        last_purchase = Purchase.objects.filter(
            purchase_number__startswith=f'PO-{year}{month}'
        ).order_by('-purchase_number').first()
        
        if last_purchase:
            last_num = int(last_purchase.purchase_number.split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
        purchase_number = f'PO-{year}{month}-{new_num:04d}'
        
        # Create purchase with generated number
        serializer.save(purchase_number=purchase_number)
    
    @action(detail=True, methods=['patch'])
    def update_item(self, request, pk=None):
        """Update a single purchase item"""
        purchase = self.get_object()
        item_id = request.data.get('item_id')
        
        if not item_id:
            return Response(
                {'error': 'item_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            purchase_item = PurchaseItem.objects.get(id=item_id, purchase=purchase)
        except PurchaseItem.DoesNotExist:
            return Response(
                {'error': 'Item not found in this purchase'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if status is changing to received
        old_status = purchase_item.status
        new_status = request.data.get('status', old_status)
        
        serializer = PurchaseItemUpdateSerializer(purchase_item, data=request.data, partial=True)
        
        if serializer.is_valid():
            # Save the item update
            updated_item = serializer.save()
            
            # If status changed to received, update inventory
            if old_status != 'received' and new_status == 'received':
                try:
                    self._update_inventory_on_receive(updated_item)
                except Exception as e:
                    return Response(
                        {'warning': f'Item updated but inventory update failed: {str(e)}'},
                        status=status.HTTP_207_MULTI_STATUS
                    )
            
            # Return updated purchase data with all items
            purchase_serializer = PurchaseSerializer(purchase)
            return Response(purchase_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def _update_inventory_on_receive(self, purchase_item):
        """Update inventory when an item is received"""
        # Get or create default location
        location = Location.objects.filter(is_active=True).first()
        if not location:
            location = Location.objects.create(
                name='Default',
                code='DEF',
                is_active=True
            )
        
        # Update or create stock
        stock, created = Stock.objects.get_or_create(
            item=purchase_item.item,
            location=location,
            defaults={'quantity': 0}
        )
        
        # Add the received quantity to existing stock
        stock.quantity += purchase_item.quantity
        stock.save()
        
        # Create stock transaction record
        StockTransaction.objects.create(
            transaction_type='purchase',
            item=purchase_item.item,
            location=location,
            quantity=purchase_item.quantity,
            reference=purchase_item.purchase.purchase_number,
            notes=f'Purchase item received: {purchase_item.item.name} (Qty: {purchase_item.quantity})'
        )
    
    @action(detail=True, methods=['get'])
    def items_by_status(self, request, pk=None):
        """Get items in a purchase grouped by status"""
        purchase = self.get_object()
        
        items = purchase.items.all()
        
        # Group by status
        draft_items = items.filter(status='draft')
        ordered_items = items.filter(status='ordered')
        received_items = items.filter(status='received')
        cancelled_items = items.filter(status='cancelled')
        
        data = {
            'purchase_number': purchase.purchase_number,
            'draft': PurchaseItemSerializer(draft_items, many=True).data,
            'ordered': PurchaseItemSerializer(ordered_items, many=True).data,
            'received': PurchaseItemSerializer(received_items, many=True).data,
            'cancelled': PurchaseItemSerializer(cancelled_items, many=True).data,
            'summary': {
                'total_items': items.count(),
                'draft_count': draft_items.count(),
                'ordered_count': ordered_items.count(),
                'received_count': received_items.count(),
                'cancelled_count': cancelled_items.count(),
                'total_received_value': sum(
                    item.quantity * item.unit_price for item in received_items
                )
            }
        }
        
        return Response(data)
    
    @action(detail=False, methods=['get'])
    def pending_receipt(self, request):
        """Get items pending receipt"""
        pending_items = PurchaseItem.objects.filter(
            status='ordered',
            purchase__expected_date__lte=timezone.now().date() + timedelta(days=7)
        ).select_related('purchase', 'item').order_by('purchase__expected_date')
        
        # Group by purchase for response
        purchases_dict = {}
        for item in pending_items:
            if item.purchase.id not in purchases_dict:
                purchases_dict[item.purchase.id] = {
                    'purchase': PurchaseSerializer(item.purchase).data,
                    'items': []
                }
            purchases_dict[item.purchase.id]['items'].append(
                PurchaseItemSerializer(item).data
            )
        
        return Response(list(purchases_dict.values()))
    
    @action(detail=False, methods=['get'])
    def active_orders(self, request):
        """Get active orders (items with draft or ordered status)"""
        active_items = PurchaseItem.objects.filter(
            status__in=['draft', 'ordered']
        ).select_related('purchase', 'item').order_by('purchase__purchase_date')
        
        # Group by purchase
        purchases_dict = {}
        for item in active_items:
            if item.purchase.id not in purchases_dict:
                purchases_dict[item.purchase.id] = {
                    'purchase': PurchaseSerializer(item.purchase).data,
                    'items': []
                }
            purchases_dict[item.purchase.id]['items'].append(
                PurchaseItemSerializer(item).data
            )
        
        return Response(list(purchases_dict.values()))
    
    @action(detail=False, methods=['get'])
    def received_items(self, request):
        """Get received items with date filtering"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        received_items = PurchaseItem.objects.filter(status='received')
        
        if start_date:
            received_items = received_items.filter(received_date__gte=start_date)
        if end_date:
            received_items = received_items.filter(received_date__lte=end_date)
        
        received_items = received_items.select_related('purchase', 'item').order_by('-received_date')
        
        page = self.paginate_queryset(received_items)
        if page is not None:
            serializer = PurchaseItemSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = PurchaseItemSerializer(received_items, many=True)
        return Response(serializer.data)


class PurchaseReportView(APIView):
    """Purchase report generation with item-level status"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        period = request.query_params.get('period', 'month')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Build date filter
        date_filter = Q()
        if start_date and end_date:
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                date_filter = Q(purchase__purchase_date__range=[start, end])
            except ValueError:
                return Response(
                    {'error': 'Invalid date format. Use YYYY-MM-DD'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            # Default to last 30 days
            thirty_days_ago = timezone.now().date() - timedelta(days=30)
            date_filter = Q(purchase__purchase_date__gte=thirty_days_ago)
        
        # Get purchase item data for received items only
        received_items = PurchaseItem.objects.filter(
            date_filter,
            status='received'
        ).select_related('purchase', 'item')
        
        # Calculate totals
        total_purchases_value = received_items.aggregate(
            total=Sum(F('quantity') * F('unit_price'))
        )['total'] or 0
        
        total_items_purchased = received_items.aggregate(
            total=Sum('quantity')
        )['total'] or 0
        
        # Top suppliers by received items
        top_suppliers = received_items.values(
            'purchase__supplier__company_name', 
            'purchase__supplier__id'
        ).annotate(
            total_spent=Sum(F('quantity') * F('unit_price')),
            items_received=Sum('quantity'),
            order_count=Count('purchase', distinct=True)
        ).order_by('-total_spent')[:10]
        
        # Top purchased items
        top_items = received_items.values(
            'item__name', 
            'item__sku',
            'item__id'
        ).annotate(
            quantity_purchased=Sum('quantity'),
            total_cost=Sum(F('quantity') * F('unit_price')),
            avg_price=Avg(F('unit_price'))
        ).order_by('-quantity_purchased')[:10]
        
        # Status distribution
        status_counts = PurchaseItem.objects.filter(
            purchase__purchase_date__gte=thirty_days_ago
        ).values('status').annotate(
            count=Count('id'),
            total_value=Sum(F('quantity') * F('unit_price'))
        )
        
        report_data = {
            'period': period,
            'start_date': start_date or thirty_days_ago.strftime('%Y-%m-%d'),
            'end_date': end_date or timezone.now().date().strftime('%Y-%m-%d'),
            'total_received_value': total_purchases_value,
            'total_items_received': total_items_purchased,
            'received_order_count': received_items.values('purchase').distinct().count(),
            'top_suppliers': list(top_suppliers),
            'top_items': list(top_items),
            'status_distribution': list(status_counts),
            'average_purchase_value': total_purchases_value / received_items.values('purchase').distinct().count() 
                if received_items.values('purchase').distinct().count() > 0 else 0,
        }
        
        return Response(report_data)





# =========================
# SALE MANAGEMENT VIEWS
# =========================

class SaleViewSet(viewsets.ModelViewSet):
    """CRUD for sales orders"""
    queryset = Sale.objects.select_related('customer').prefetch_related('items').all()
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter, filters.SearchFilter]
    filterset_fields = ['customer']
    search_fields = ['sale_number', 'customer__company_name', 'customer__first_name', 'customer__last_name']
    ordering_fields = ['sale_date', 'ordered_date']
    ordering = ['-sale_date']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return SaleCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return SaleCreateSerializer  # Use the same serializer for updates
        return SaleSerializer
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filter by item status if provided
        item_status = self.request.query_params.get('item_status', None)
        if item_status:
            queryset = queryset.filter(items__status=item_status).distinct()
        
        return queryset
    
    @transaction.atomic
    def perform_create(self, serializer):
        """Generate sale number and create sale"""
        today = timezone.now().date()
        year = today.strftime('%Y')
        month = today.strftime('%m')
        
        last_sale = Sale.objects.filter(
            sale_number__startswith=f'SO-{year}{month}'
        ).order_by('-sale_number').first()
        
        if last_sale:
            last_num = int(last_sale.sale_number.split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
        sale_number = f'SO-{year}{month}-{new_num:04d}'
        serializer.save(sale_number=sale_number)
    
    @transaction.atomic
    def perform_update(self, serializer):
        """Update sale with validation"""
        serializer.save()



class SalesReportView(APIView):
    """Sales report generation"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        period = request.query_params.get('period', 'month')  # day, week, month, year
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Build date filter
        date_filter = Q()
        if start_date and end_date:
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                date_filter = Q(sale_date__range=[start, end])
            except ValueError:
                return Response(
                    {'error': 'Invalid date format. Use YYYY-MM-DD'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            # Default to last 30 days
            thirty_days_ago = timezone.now().date() - timedelta(days=30)
            date_filter = Q(sale_date__gte=thirty_days_ago)
        
        # Get sales data
        sales = Sale.objects.filter(
            date_filter,
            status='confirmed'
        ).prefetch_related('items')
        
        # Calculate totals
        total_sales = sales.aggregate(
            total=Sum('items__quantity' * 'items__unit_price')
        )['total'] or 0
        
        total_items_sold = sales.aggregate(
            total=Sum('items__quantity')
        )['total'] or 0
        
        # Top selling items
        top_items = SaleItem.objects.filter(
            sale__in=sales
        ).values('item__name', 'item__sku').annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum(F('quantity') * F('unit_price'))
        ).order_by('-quantity_sold')[:10]
        
        # Sales by customer
        sales_by_customer = sales.values('customer__company_name', 'customer__id').annotate(
            total_sales=Sum('items__quantity' * 'items__unit_price'),
            order_count=Count('id')
        ).order_by('-total_sales')
        
        report_data = {
            'period': period,
            'start_date': start_date,
            'end_date': end_date,
            'total_sales': total_sales,
            'total_items_sold': total_items_sold,
            'average_order_value': total_sales / sales.count() if sales.count() > 0 else 0,
            'order_count': sales.count(),
            'top_items': list(top_items),
            'sales_by_customer': list(sales_by_customer),
            'sales_trend': self._get_sales_trend(period, start_date, end_date)
        }
        
        return Response(report_data)
    
    def _get_sales_trend(self, period, start_date, end_date):
        """Get sales trend data"""
        if period == 'day':
            group_by = TruncDate('sale_date')
        elif period == 'week':
            # You might need a custom function for week grouping
            group_by = TruncDate('sale_date')
        elif period == 'month':
            group_by = TruncMonth('sale_date')
        else:
            group_by = TruncMonth('sale_date')
        
        sales_trend = Sale.objects.filter(
            status='confirmed'
        ).annotate(
            period=group_by
        ).values('period').annotate(
            total_sales=Sum('items__quantity' * 'items__unit_price'),
            order_count=Count('id')
        ).order_by('period')
        
        return list(sales_trend)



# =========================
# STOCK MANAGEMENT VIEWS
# =========================

class StockAdjustmentViewSet(viewsets.ModelViewSet):
    """CRUD for stock adjustments"""
    queryset = StockAdjustment.objects.select_related('item', 'location').all()
    serializer_class = StockAdjustmentSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['adjustment_type', 'item', 'location']
    ordering_fields = ['created_date']
    ordering = ['-created_date']
    
    def perform_create(self, serializer):
        """Create stock adjustment and update stock"""
        adjustment = serializer.save()
        
        # Update stock
        try:
            stock, created = Stock.objects.get_or_create(
                item=adjustment.item,
                location=adjustment.location,
                defaults={'quantity': 0}
            )
            
            if adjustment.adjustment_type == 'add':
                stock.quantity += adjustment.quantity
            elif adjustment.adjustment_type == 'remove':
                stock.quantity = max(0, stock.quantity - adjustment.quantity)
            elif adjustment.adjustment_type in ['correction', 'damage']:
                stock.quantity = adjustment.quantity
            
            stock.save()
            
            # Create stock transaction
            StockTransaction.objects.create(
                transaction_type='adjustment',
                item=adjustment.item,
                location=adjustment.location,
                quantity=adjustment.quantity if adjustment.adjustment_type == 'add' else -adjustment.quantity,
                reference=f'Adjustment-{adjustment.id}',
                notes=adjustment.reason
            )
            
        except Exception as e:
            logger.error(f"Error updating stock for adjustment: {str(e)}")
            # You might want to delete the adjustment or handle this differently


class StockTransferViewSet(viewsets.ModelViewSet):
    """CRUD for stock transfers"""
    queryset = StockTransfer.objects.select_related('from_location', 'to_location').all()
    serializer_class = StockTransferSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'from_location', 'to_location']
    ordering_fields = ['created_date']
    ordering = ['-created_date']
    
    def perform_create(self, serializer):
        """Generate transfer number and create transfer"""
        # Generate transfer number
        today = timezone.now().date()
        year = today.strftime('%Y')
        month = today.strftime('%m')
        
        last_transfer = StockTransfer.objects.filter(
            transfer_number__startswith=f'TR-{year}{month}'
        ).order_by('-transfer_number').first()
        
        if last_transfer:
            last_num = int(last_transfer.transfer_number.split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
        transfer_number = f'TR-{year}{month}-{new_num:04d}'
        
        serializer.save(transfer_number=transfer_number)
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a stock transfer"""
        transfer = self.get_object()
        
        if transfer.status == 'completed':
            return Response(
                {'error': 'Transfer already completed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        transfer.status = 'completed'
        transfer.save()
        
        return Response({'status': 'Transfer completed'})


class StockTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only view for stock transactions (audit trail)"""
    queryset = StockTransaction.objects.select_related('item', 'location').all()
    serializer_class = StockTransactionSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = LargeResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['transaction_type', 'item', 'location']
    ordering_fields = ['created_date', 'quantity']
    ordering = ['-created_date']
    
    @action(detail=False, methods=['get'])
    def item_history(self, request):
        """Get transaction history for specific item"""
        item_id = request.query_params.get('item_id')
        if not item_id:
            return Response(
                {'error': 'item_id parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            item = InventoryItem.objects.get(id=item_id)
            transactions = self.get_queryset().filter(item=item).order_by('-created_date')
            
            page = self.paginate_queryset(transactions)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            
            serializer = self.get_serializer(transactions, many=True)
            return Response(serializer.data)
            
        except InventoryItem.DoesNotExist:
            return Response(
                {'error': 'Item not found'},
                status=status.HTTP_404_NOT_FOUND
            )


# =========================
# REPORTING VIEWS
# =========================


class InventoryReportView(APIView):
    """Inventory report generation"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # Stock summary
        total_items = InventoryItem.objects.filter(status='active').count()
        total_stock_value = Stock.objects.select_related('item').aggregate(
            total_value=Sum(F('quantity') * F('item__cost_price'))
        )['total_value'] or 0
        
        # Stock by category
        stock_by_category = Stock.objects.select_related('item__category').filter(
            quantity__gt=0
        ).values('item__category__name').annotate(
            total_value=Sum(F('quantity') * F('item__cost_price')),
            total_quantity=Sum('quantity'),
            item_count=Count('item', distinct=True)
        ).order_by('-total_value')
        
        # Low stock report
        low_stock = Stock.objects.select_related('item').filter(
            quantity__gt=0,
            quantity__lte=F('item__reorder_quantity')
        ).values(
            'item__name', 'item__sku', 'item__reorder_quantity'
        ).annotate(
            current_stock=Sum('quantity'),
            locations=Count('location', distinct=True)
        ).order_by('current_stock')
        
        # Non-moving items (no sales in last 90 days)
        ninety_days_ago = timezone.now().date() - timedelta(days=90)
        sold_items = SaleItem.objects.filter(
            sale__sale_date__gte=ninety_days_ago,
            sale__status='confirmed'
        ).values_list('item_id', flat=True).distinct()
        
        non_moving_items = InventoryItem.objects.filter(
            status='active'
        ).exclude(
            id__in=sold_items
        ).values('name', 'sku', 'category__name').annotate(
            total_stock=Coalesce(Sum('stock__quantity'), Value(0)),
            stock_value=Coalesce(Sum(F('stock__quantity') * F('cost_price')), Value(0))
        ).filter(total_stock__gt=0).order_by('-stock_value')
        
        report_data = {
            'total_items': total_items,
            'total_stock_value': total_stock_value,
            'stock_by_category': list(stock_by_category),
            'low_stock_items': list(low_stock),
            'non_moving_items': list(non_moving_items),
            'inventory_turnover': self._calculate_turnover_ratio(),
        }
        
        return Response(report_data)
    
    def _calculate_turnover_ratio(self):
        """Calculate inventory turnover ratio"""
        try:
            # Cost of Goods Sold (from sales)
            ninety_days_ago = timezone.now().date() - timedelta(days=90)
            cogs = SaleItem.objects.filter(
                sale__sale_date__gte=ninety_days_ago,
                sale__status='confirmed'
            ).aggregate(
                total=Sum(F('quantity') * 'item__cost_price')
            )['total'] or 0
            
            # Average inventory value
            avg_inventory = Stock.objects.select_related('item').aggregate(
                avg_value=Avg(F('quantity') * F('item__cost_price'))
            )['avg_value'] or 0
            
            if avg_inventory > 0:
                turnover_ratio = cogs / avg_inventory
            else:
                turnover_ratio = 0
                
            return turnover_ratio
            
        except Exception as e:
            logger.error(f"Error calculating turnover ratio: {str(e)}")
            return 0


class PurchaseReportView(APIView):
    """Purchase report generation"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        period = request.query_params.get('period', 'month')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # Build date filter
        date_filter = Q()
        if start_date and end_date:
            try:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                date_filter = Q(purchase_date__range=[start, end])
            except ValueError:
                return Response(
                    {'error': 'Invalid date format. Use YYYY-MM-DD'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            # Default to last 30 days
            thirty_days_ago = timezone.now().date() - timedelta(days=30)
            date_filter = Q(purchase_date__gte=thirty_days_ago)
        
        # Get purchase data
        purchases = Purchase.objects.filter(
            date_filter,
            status='received'
        ).prefetch_related('items')
        
        # Calculate totals
        total_purchases = purchases.aggregate(
            total=Sum('items__quantity' * 'items__unit_price')
        )['total'] or 0
        
        total_items_purchased = purchases.aggregate(
            total=Sum('items__quantity')
        )['total'] or 0
        
        # Top suppliers
        top_suppliers = purchases.values('supplier__company_name', 'supplier__id').annotate(
            total_spent=Sum('items__quantity' * 'items__unit_price'),
            order_count=Count('id')
        ).order_by('-total_spent')[:10]
        
        # Top purchased items
        top_items = PurchaseItem.objects.filter(
            purchase__in=purchases
        ).values('item__name', 'item__sku').annotate(
            quantity_purchased=Sum('quantity'),
            total_cost=Sum(F('quantity') * F('unit_price'))
        ).order_by('-quantity_purchased')[:10]
        
        report_data = {
            'period': period,
            'start_date': start_date,
            'end_date': end_date,
            'total_purchases': total_purchases,
            'total_items_purchased': total_items_purchased,
            'purchase_count': purchases.count(),
            'top_suppliers': list(top_suppliers),
            'top_items': list(top_items),
            'average_purchase_value': total_purchases / purchases.count() if purchases.count() > 0 else 0,
        }
        
        return Response(report_data)


# =========================
# QUICK ACTIONS VIEWS
# =========================

class QuickActionsView(APIView):
    """Quick actions for common operations"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        action = request.data.get('action')
        
        if action == 'add_item':
            # Quick item add
            serializer = InventoryItemDetailSerializer(data=request.data.get('item'))
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        elif action == 'add_category':
            # Quick category add
            serializer = CategorySerializer(data=request.data.get('category'))
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        elif action == 'add_supplier':
            # Quick supplier add
            serializer = SupplierSerializer(data=request.data.get('supplier'))
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        elif action == 'add_customer':
            # Quick customer add
            serializer = CustomerSerializer(data=request.data.get('customer'))
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        elif action == 'adjust_stock':
            # Quick stock adjustment
            serializer = StockAdjustmentSerializer(data=request.data.get('adjustment'))
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        else:
            return Response(
                {'error': 'Invalid action'},
                status=status.HTTP_400_BAD_REQUEST
            )


# =========================
# SEARCH VIEW
# =========================

class GlobalSearchView(APIView):
    """Global search across all models"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        search_term = request.query_params.get('q', '')
        
        if not search_term or len(search_term) < 2:
            return Response({'error': 'Search term must be at least 2 characters'})
        
        results = {}
        
        # Search inventory items
        items = InventoryItem.objects.filter(
            Q(sku__icontains=search_term) |
            Q(name__icontains=search_term) |
            Q(description__icontains=search_term)
        ).filter(status='active')[:10]
        results['items'] = InventoryItemListSerializer(items, many=True).data
        
        # Search customers
        customers = Customer.objects.filter(
            Q(first_name__icontains=search_term) |
            Q(last_name__icontains=search_term) |
            Q(company_name__icontains=search_term) |
            Q(email__icontains=search_term)
        ).filter(is_active=True)[:10]
        results['customers'] = CustomerSerializer(customers, many=True).data
        
        # Search suppliers
        suppliers = Supplier.objects.filter(
            Q(first_name__icontains=search_term) |
            Q(last_name__icontains=search_term) |
            Q(company_name__icontains=search_term) |
            Q(email__icontains=search_term)
        ).filter(is_active=True)[:10]
        results['suppliers'] = SupplierSerializer(suppliers, many=True).data
        
        # Search sales
        sales = Sale.objects.filter(
            Q(sale_number__icontains=search_term) |
            Q(notes__icontains=search_term)
        )[:10]
        results['sales'] = SaleSerializer(sales, many=True).data
        
        # Search purchases
        purchases = Purchase.objects.filter(
            Q(purchase_number__icontains=search_term) |
            Q(notes__icontains=search_term)
        )[:10]
        results['purchases'] = PurchaseSerializer(purchases, many=True).data
        
        return Response(results)


# =========================
# LOCATION VIEWS
# =========================

class LocationViewSet(viewsets.ModelViewSet):
    """CRUD for locations"""
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_active']
    search_fields = ['name', 'address']
    
    @action(detail=True, methods=['get'])
    def stock(self, request, pk=None):
        """Get all stock in a location"""
        location = self.get_object()
        stocks = Stock.objects.filter(location=location).select_related('item')
        serializer = StockWithItemSerializer(stocks, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def transactions(self, request, pk=None):
        """Get all transactions for a location"""
        location = self.get_object()
        transactions = StockTransaction.objects.filter(location=location).select_related('item')
        serializer = StockTransactionSerializer(transactions, many=True)
        return Response(serializer.data)
        