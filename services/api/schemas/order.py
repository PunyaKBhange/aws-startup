# Order Pydantic Schemas
# Data validation and serialization for order endpoints

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum
from decimal import Decimal

class OrderStatus(str, Enum):
    """Order status enumeration"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"

class OrderItem(BaseModel):
    """Individual item in an order"""
    product_id: str
    product_name: str
    quantity: int = Field(..., gt=0, description="Quantity must be greater than 0")
    unit_price: Decimal = Field(..., gt=0, description="Price must be greater than 0")
    
    class Config:
        schema_extra = {
            "example": {
                "product_id": "prod-123",
                "product_name": "Widget",
                "quantity": 2,
                "unit_price": 29.99
            }
        }

class OrderCreate(BaseModel):
    """Schema for creating a new order"""
    user_id: str
    items: List[OrderItem] = Field(..., min_items=1, description="Order must have at least one item")
    notes: Optional[str] = Field(None, max_length=500)
    
    class Config:
        schema_extra = {
            "example": {
                "user_id": "user-123",
                "items": [
                    {
                        "product_id": "prod-123",
                        "product_name": "Widget",
                        "quantity": 2,
                        "unit_price": 29.99
                    }
                ],
                "notes": "Please deliver before 5 PM"
            }
        }

class OrderResponse(BaseModel):
    """Schema for order response"""
    order_id: str
    user_id: str
    status: OrderStatus
    items: List[OrderItem]
    total_amount: Decimal
    created_at: datetime
    notes: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "order_id": "order-456",
                "user_id": "user-123",
                "status": "completed",
                "items": [
                    {
                        "product_id": "prod-123",
                        "product_name": "Widget",
                        "quantity": 2,
                        "unit_price": 29.99
                    }
                ],
                "total_amount": 59.98,
                "created_at": "2024-01-15T10:30:00Z",
                "notes": "Please deliver before 5 PM"
            }
        }
