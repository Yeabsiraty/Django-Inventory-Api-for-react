from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db import transaction
from .models import (
    Purchase, PurchaseItem, Sale, SaleItem, 
    StockAdjustment, StockTransfer, StockTransaction
)

@receiver(post_save, sender=StockAdjustment)
def create_transaction_on_adjustment(sender, instance, created, **kwargs):
    """
    Create stock transaction when adjustment is made
    """
    if created:
        # Determine quantity sign based on adjustment type
        if instance.adjustment_type == 'add':
            quantity = instance.quantity
        else:
            quantity = -instance.quantity
        
        StockTransaction.objects.create(
            transaction_type='adjustment',
            item=instance.item,
            location=instance.location,
            quantity=quantity,
            reference=f'ADJ-{instance.id}',
            notes=instance.reason
        )

@receiver(post_save, sender=Purchase)
def update_purchase_status(sender, instance, created, **kwargs):
    """
    Update stock when purchase is received
    """
    if instance.status == 'received' and not created:
        # This would be handled in the view, but signal as backup
        pass

@receiver(post_save, sender=Sale)
def update_sale_status(sender, instance, created, **kwargs):
    """
    Update stock when sale is confirmed
    """
    if instance.status == 'confirmed' and not created:
        # This would be handled in the view, but signal as backup
        pass