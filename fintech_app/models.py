from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# 12-digit numeric validator for Aadhar Card (identity_card_tracking)
aadhar_validator = RegexValidator(
    regex=r'^\d{12}$',
    message='Aadhar card number must be exactly 12 digits.'
)

class User(models.Model):
    user_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, unique=True)
    password = models.CharField(max_length=255)  # Stored hashed
    
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('employee', 'Employee'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)

    class Meta:
        db_table = 'users'

    def __str__(self):
        return f"{self.name} ({self.role})"


class Customer(models.Model):
    customer_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=15, unique=True)  # Customer Login ID
    password = models.CharField(max_length=255)  # Stored hashed
    
    # identity_card_tracking renamed/labeled as Aadhar Card with 12-digit constraint
    identity_card_tracking = models.CharField(
        max_length=50, 
        unique=True, 
        validators=[aadhar_validator],
        verbose_name="Aadhar Card Number"
    )
    place_of_living = models.CharField(max_length=255)
    occupation = models.CharField(max_length=100)
    dependent_name = models.CharField(max_length=100)
    dependent_phone_number = models.CharField(max_length=15)
    
    # Financial precision fields
    outstanding_principal = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    accumulated_interest = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    next_interest_date = models.DateField(null=True, blank=True)
    monthly_interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=2.00)
    
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, db_column='created_by')

    class Meta:
        db_table = 'customers'

    def __str__(self):
        return f"{self.name} ({self.phone_number})"

    # SOFT DELETION LAW: Prevent physical delete from Django ORM
    def delete(self, *args, **kwargs):
        raise ValidationError("Physical deletion of customer records is prohibited to preserve financial audit trail. Set status to 'inactive' instead.")


class LoanRequest(models.Model):
    request_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, db_column='customer_id')
    requested_amount = models.DecimalField(max_digits=12, decimal_places=2)
    
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')

    class Meta:
        db_table = 'loan_requests'

    def __str__(self):
        return f"Request #{self.request_id} - {self.customer.name} ({self.requested_amount})"


class Transaction(models.Model):
    transaction_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, db_column='customer_id')
    processed_by = models.ForeignKey(User, on_delete=models.PROTECT, db_column='processed_by')
    request = models.ForeignKey(LoanRequest, on_delete=models.PROTECT, db_column='request_id', null=True, blank=True)
    
    TRANSACTION_TYPE_CHOICES = (
        ('loan_disbursal', 'Loan Disbursal'),
        ('repayment', 'Repayment'),
    )
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    
    PAYMENT_MODE_CHOICES = (
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank_transfer', 'Bank Transfer'),
    )
    payment_mode = models.CharField(max_length=20, choices=PAYMENT_MODE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'transactions'

    def __str__(self):
        return f"Tx #{self.transaction_id} - {self.transaction_type} - {self.amount}"

    # IMMUTABILITY LAW: Prevent update of existing transactions
    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Transaction records are strictly immutable and cannot be modified.")
        super().save(*args, **kwargs)

    # IMMUTABILITY LAW: Prevent deletion of transactions
    def delete(self, *args, **kwargs):
        raise ValidationError("Transaction records are strictly immutable and cannot be deleted.")
