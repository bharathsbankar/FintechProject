import datetime
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.core.exceptions import ValidationError
from fintech_app.models import User, Customer, LoanRequest, Transaction
from fintech_app.utils import add_one_month

def disburse_loan(operator, loan_request, payment_mode='bank_transfer'):
    """
    Executes the Loan Disbursal workflow:
    1. Updates the loan request status to approved.
    2. Increases customer's outstanding principal.
    3. Sets next interest date to exactly 1 month from today.
    4. Records an immutable transaction.
    Runs inside an atomic transaction.
    """
    if loan_request.status != 'pending':
        raise ValidationError("This loan request has already been processed.")
        
    customer = loan_request.customer
    if customer.status != 'active':
        raise ValidationError("Cannot disburse a loan to an inactive customer.")
        
    with transaction.atomic():
        # Lock rows to prevent race conditions (select_for_update)
        customer = Customer.objects.select_for_update().get(pk=customer.pk)
        
        amount = loan_request.requested_amount
        
        # Update customer balance
        customer.outstanding_principal += amount
        customer.next_interest_date = add_one_month(datetime.date.today())
        customer.save()
        
        # Update request status
        loan_request.status = 'approved'
        loan_request.save()
        
        # Create immutable transaction record
        tx = Transaction.objects.create(
            customer=customer,
            processed_by=operator,
            request=loan_request,
            transaction_type='loan_disbursal',
            amount=amount,
            payment_mode=payment_mode
        )
        
    return tx


def record_repayment(operator, customer, amount, payment_mode):
    """
    Executes the Repayment Amortization (U.S. Rule Method):
    1. The incoming money pays off accumulated interest FIRST.
    2. Any remaining funds are applied to outstanding principal.
    3. Records an immutable transaction.
    Runs inside an atomic transaction.
    """
    if amount <= Decimal('0.00'):
        raise ValidationError("Repayment amount must be positive and greater than zero.")
        
    if customer.status != 'active':
        raise ValidationError("Cannot process payment for an inactive customer.")
        
    with transaction.atomic():
        # Lock row
        customer = Customer.objects.select_for_update().get(pk=customer.pk)
        
        interest_due = customer.accumulated_interest
        
        if amount <= interest_due:
            # Pay interest only
            customer.accumulated_interest -= amount
        else:
            # Clear interest, pay remaining towards principal
            customer.accumulated_interest = Decimal('0.00')
            remaining_principal_payment = amount - interest_due
            
            # Principal cannot go below 0 (if user overpays, we caps principal reduction at current balance)
            if remaining_principal_payment > customer.outstanding_principal:
                # We can either raise an error or cap it. NBFCs usually cap it or return change,
                # let's cap it or allow negative principal? 
                # "outstanding principal" usually cannot go negative in basic ledger.
                # Let's cap principal reduction and put remainder elsewhere, or allow it.
                # Let's cap it at current outstanding principal to prevent negative liabilities.
                remaining_principal_payment = customer.outstanding_principal
                
            customer.outstanding_principal -= remaining_principal_payment
            
        customer.save()
        
        # Create immutable transaction record
        tx = Transaction.objects.create(
            customer=customer,
            processed_by=operator,
            request=None,
            transaction_type='repayment',
            amount=amount,
            payment_mode=payment_mode
        )
        
    return tx
