# from django.urls import path, include
# from rest_framework.routers import DefaultRouter
# from . import views
# from rest_framework_simplejwt.views import (
#     TokenObtainPairView,
#     TokenRefreshView,
#     TokenVerifyView
# )
# # Create router
# router = DefaultRouter()

# # Master Data
# router.register(r'locations', views.LocationViewSet)
# router.register(r'suppliers', views.SupplierViewSet)
# router.register(r'customers', views.CustomerViewSet)

# # Item Structure
# router.register(r'item-types', views.ItemTypeViewSet)
# router.register(r'categories', views.CategoryViewSet)
# router.register(r'items', views.InventoryItemViewSet)

# # Stock Management
# router.register(r'stock', views.StockViewSet)
# router.register(r'batches', views.ItemBatchViewSet)
# router.register(r'stock-adjustments', views.StockAdjustmentViewSet)
# router.register(r'stock-transfers', views.StockTransferViewSet)
# router.register(r'stock-transactions', views.StockTransactionViewSet)

# # Purchase & Sales
# router.register(r'purchases', views.PurchaseViewSet)
# router.register(r'sales', views.SaleViewSet)

# urlpatterns = [

#     path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
#     path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
#     path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),

#     # Dashboard
#     path('dashboard/', views.DashboardView.as_view()),
#     path('dashboard/charts/', views.DashboardChartDataView.as_view()),
    
#     # Search
#     path('search/', views.GlobalSearchView.as_view()),
    
#     # Reports
#     path('reports/sales/', views.SalesReportView.as_view()),
#     path('reports/inventory/', views.InventoryReportView.as_view()),
#     path('reports/purchases/', views.PurchaseReportView.as_view()),
    
#     # Quick Actions
#     path('quick-actions/', views.QuickActionsView.as_view()),
    
#     # Include all router URLs
#     path('', include(router.urls)),
# ]

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView
)

# Create router
router = DefaultRouter()

# Master Data
router.register(r'locations', views.LocationViewSet)
router.register(r'suppliers', views.SupplierViewSet)
router.register(r'customers', views.CustomerViewSet)

# Item Structure
router.register(r'item-types', views.ItemTypeViewSet)
router.register(r'categories', views.CategoryViewSet)
router.register(r'items', views.InventoryItemViewSet)

# Stock Management
router.register(r'stock', views.StockViewSet)
router.register(r'batches', views.ItemBatchViewSet)
router.register(r'stock-adjustments', views.StockAdjustmentViewSet)
router.register(r'stock-transfers', views.StockTransferViewSet)
router.register(r'stock-transactions', views.StockTransactionViewSet)

# Purchase & Sales
router.register(r'purchases', views.PurchaseViewSet)

router.register(r'sales', views.SaleViewSet)

urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),

    # Dashboard
    path('dashboard/', views.DashboardView.as_view()),
    path('dashboard/charts/', views.DashboardChartDataView.as_view()),
    
    # Search
    path('search/', views.GlobalSearchView.as_view()),
    
    # Reports
    path('reports/sales/', views.SalesReportView.as_view()),
    path('reports/inventory/', views.InventoryReportView.as_view()),
    path('reports/purchases/', views.PurchaseReportView.as_view()),
    
    # Quick Actions
    path('quick-actions/', views.QuickActionsView.as_view()),
    
    # Custom purchase endpoints
    path('purchases/active/', views.PurchaseViewSet.as_view({'get': 'active_orders'})),
    path('purchases/pending-receipt/', views.PurchaseViewSet.as_view({'get': 'pending_receipt'})),
    
    # Include all router URLs
    path('', include(router.urls)),
]