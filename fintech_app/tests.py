import datetime
from decimal import Decimal
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.auth.hashers import make_password
from django.utils import timezone

from fintech_app.models import User, Customer, LoanRequest, Transaction
from fintech_app.services import disburse_loan, record_repayment
from fintech_app.utils import add_one_month
from django.core.management import call_command

class FinTechCoreTestCase(TestCase):
    
    def setUp(self):
        # Create a system operator (Employee)
        self.operator = User.objects.create(
            name="Test Employee",
            email="test_emp@em.sca.in",
            password=make_password("qwerty"),
            role="employee"
        )
        
        # Create a borrower customer
        self.customer = Customer.objects.create(
            name="Rahul Sharma",
            phone_number="9876543210",
            password=make_password("qwerty"),
            identity_card_tracking="123456789012",  # 12 digits
            place_of_living="Bangalore",
            occupation="IT Services",
            dependent_name="Mrs. Sharma",
            dependent_phone_number="9876543211",
            monthly_interest_rate=Decimal('2.00'),
            created_by=self.operator
        )

    # 1. SOFT DELETION LAW TEST
    def test_customer_soft_deletion_only(self):
        """
        Verify that physical deletion is prohibited and raises ValidationError, 
        and that soft deactivation works.
        """
        # Try to delete physically
        with self.assertRaises(ValidationError):
            self.customer.delete()
            
        # Verify customer still exists in database
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())
        
        # Verify soft delete (toggling status flag) works
        self.customer.status = 'inactive'
        self.customer.save()
        
        updated_cust = Customer.objects.get(pk=self.customer.pk)
        self.assertEqual(updated_cust.status, 'inactive')

    # 2. ABSOLUTE IMMUTABILITY TEST
    def test_transaction_immutability(self):
        """
        Verify that transaction records cannot be updated or deleted.
        """
        # Create a transaction
        tx = Transaction.objects.create(
            customer=self.customer,
            processed_by=self.operator,
            transaction_type='repayment',
            amount=Decimal('500.00'),
            payment_mode='upi'
        )
        
        # Check that editing raises ValidationError
        tx.amount = Decimal('600.00')
        with self.assertRaises(ValidationError):
            tx.save()
            
        # Check that deleting raises ValidationError
        with self.assertRaises(ValidationError):
            tx.delete()
            
        # Verify transaction still exists with unchanged value
        db_tx = Transaction.objects.get(pk=tx.pk)
        self.assertEqual(db_tx.amount, Decimal('500.00'))

    # 3. LOAN LIFECYCLE & DISBursal test
    def test_loan_disbursal_flow(self):
        """
        Verify that loan request approval increases customer principal,
        advances interest date by 1 month, and writes a ledger entry.
        """
        loan_req = LoanRequest.objects.create(
            customer=self.customer,
            requested_amount=Decimal('10000.00'),
            status='pending'
        )
        
        disburse_loan(self.operator, loan_req, payment_mode='bank_transfer')
        
        # Refresh customer from DB
        self.customer.refresh_from_db()
        loan_req.refresh_from_db()
        
        self.assertEqual(loan_req.status, 'approved')
        self.assertEqual(self.customer.outstanding_principal, Decimal('10000.00'))
        
        # Check date is set to 1 month from today
        expected_date = add_one_month(datetime.date.today())
        self.assertEqual(self.customer.next_interest_date, expected_date)
        
        # Verify immutable transaction was recorded
        tx = Transaction.objects.filter(customer=self.customer, transaction_type='loan_disbursal').first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.amount, Decimal('10000.00'))
        self.assertEqual(tx.processed_by, self.operator)

    # 4. AMORTIZATION (U.S. RULE) TEST
    def test_repayment_amortization_us_rule(self):
        """
        Verify that incoming money pays interest first, and remainder is applied to principal.
        """
        # Set up a customer with outstanding principal and accumulated interest
        self.customer.outstanding_principal = Decimal('10000.00')
        self.customer.accumulated_interest = Decimal('500.00')
        self.customer.save()
        
        # Case A: Repayment is less than interest due (amount = 300)
        record_repayment(self.operator, self.customer, Decimal('300.00'), 'upi')
        self.customer.refresh_from_db()
        
        self.assertEqual(self.customer.accumulated_interest, Decimal('200.00'))
        self.assertEqual(self.customer.outstanding_principal, Decimal('10000.00'))
        
        # Case B: Repayment exceeds remaining interest due (amount = 600)
        # Interest remaining: 200. Paid: 600.
        # Paid to Interest: 200. New Interest = 0.00
        # Remainder to Principal: 400. New Principal = 10000.00 - 400 = 9600.00
        record_repayment(self.operator, self.customer, Decimal('600.00'), 'cash')
        self.customer.refresh_from_db()
        
        self.assertEqual(self.customer.accumulated_interest, Decimal('0.00'))
        self.assertEqual(self.customer.outstanding_principal, Decimal('9600.00'))

    # 5. INTEREST ACCRUAL CALCULATION & SCHEDULING
    def test_interest_accrual_command(self):
        """
        Verify that running interest accrual command adds correct interest amount
        and updates next_interest_date by exactly 1 month.
        """
        # Prepare customer due today
        today = datetime.date.today()
        self.customer.outstanding_principal = Decimal('5000.00')
        self.customer.accumulated_interest = Decimal('100.00')
        self.customer.next_interest_date = today
        self.customer.monthly_interest_rate = Decimal('2.50')  # 2.5%
        self.customer.save()
        
        # Calculate expected interest: 5000 * 2.5% = 125
        # Running command for today
        call_command('run_interest_accrual', date=today.strftime('%Y-%m-%d'))
        
        self.customer.refresh_from_db()
        
        self.assertEqual(self.customer.accumulated_interest, Decimal('225.00'))  # 100 + 125
        self.assertEqual(self.customer.next_interest_date, add_one_month(today))
