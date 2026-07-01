from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Sum, Q
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import ValidationError

from fintech_app.models import User, Customer, LoanRequest, Transaction
from fintech_app.decorators import operator_required, admin_required, employee_required, customer_required
from fintech_app.services import disburse_loan, record_repayment

# ==========================================
# AUTHENTICATION VIEWS
# ==========================================

def login_view(request):
    """
    Unified Login View: Handles both Operator (email) and Customer (phone_number) forms.
    """
    # If already logged in, redirect to respective dashboard
    if request.session.get('operator_id'):
        try:
            op = User.objects.get(pk=request.session['operator_id'])
            return redirect('admin_dashboard' if op.role == 'admin' else 'employee_dashboard')
        except User.DoesNotExist:
            request.session.flush()
    elif request.session.get('customer_id'):
        return redirect('customer_dashboard')

    if request.method == 'POST':
        login_type = request.POST.get('login_type')

        if login_type == 'operator':
            email = request.POST.get('email', '').strip()
            password = request.POST.get('password', '')

            try:
                operator = User.objects.get(email=email)
                if check_password(password, operator.password):
                    request.session['operator_id'] = operator.user_id
                    messages.success(request, f"Welcome back, {operator.name}!")
                    if operator.role == 'admin':
                        return redirect('admin_dashboard')
                    return redirect('employee_dashboard')
                else:
                    messages.error(request, "Incorrect password. Please try again.")
            except User.DoesNotExist:
                messages.error(request, "Operator account with this email does not exist.")

        elif login_type == 'customer':
            phone_number = request.POST.get('phone_number', '').strip()
            password = request.POST.get('password', '')

            try:
                customer = Customer.objects.get(phone_number=phone_number)
                if customer.status != 'active':
                    messages.error(request, "Your account has been deactivated. Please contact support.")
                    return redirect('login')
                
                if check_password(password, customer.password):
                    request.session['customer_id'] = customer.customer_id
                    messages.success(request, f"Welcome back, {customer.name}!")
                    return redirect('customer_dashboard')
                else:
                    messages.error(request, "Incorrect password. Please try again.")
            except Customer.DoesNotExist:
                messages.error(request, "Customer account with this phone number does not exist.")
        else:
            messages.error(request, "Invalid authentication context.")

        return redirect('login')

    return render(request, 'fintech_app/login.html')


def logout_view(request):
    """
    Clears all active session contexts and logs out.
    """
    request.session.flush()
    messages.info(request, "You have been logged out successfully.")
    return redirect('login')


# ==========================================
# ADMIN DASHBOARD & OPERATOR CRUD VIEWS
# ==========================================

@admin_required
def admin_dashboard_view(request):
    """
    Admin View: Displays system metrics, operator CRUD, and global ledger audit trail.
    """
    # Calculate global metrics with decimal safety
    total_principal = Customer.objects.aggregate(Sum('outstanding_principal'))['outstanding_principal__sum'] or Decimal('0.00')
    total_interest = Customer.objects.aggregate(Sum('accumulated_interest'))['accumulated_interest__sum'] or Decimal('0.00')
    active_customers_count = Customer.objects.filter(status='active').count()
    total_transactions_count = Transaction.objects.count()

    metrics = {
        'total_principal': total_principal,
        'total_interest': total_interest,
        'active_customers_count': active_customers_count,
        'total_transactions_count': total_transactions_count
    }

    operators = User.objects.all().order_by('user_id')
    transactions = Transaction.objects.all().select_related('customer', 'processed_by').order_by('-created_at')

    context = {
        'metrics': metrics,
        'operators': operators,
        'transactions': transactions
    }
    return render(request, 'fintech_app/admin_dashboard.html', context)


@admin_required
def add_operator_view(request):
    """
    Admin Sub-action: Registers a new system operator (admin/employee).
    """
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        role = request.POST.get('role', 'employee')

        if not name or not email or not password:
            messages.error(request, "All fields are required to create an operator.")
            return redirect('admin_dashboard')

        if User.objects.filter(email=email).exists():
            messages.error(request, f"An operator with email '{email}' already exists.")
            return redirect('admin_dashboard')

        User.objects.create(
            name=name,
            email=email,
            password=make_password(password),
            role=role
        )
        messages.style_constant = messages.SUCCESS
        messages.success(request, f"Operator account for '{name}' successfully registered.")
    
    return redirect('admin_dashboard')


@admin_required
def edit_operator_view(request, operator_id):
    """
    Admin Sub-action: Modifies an existing operator.
    """
    operator = get_object_or_404(User, pk=operator_id)

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        role = request.POST.get('role', 'employee')

        if not name or not email:
            messages.error(request, "Name and Email are required.")
            return redirect('admin_dashboard')

        if User.objects.filter(email=email).exclude(pk=operator_id).exists():
            messages.error(request, f"An operator with email '{email}' already exists.")
            return redirect('admin_dashboard')

        operator.name = name
        operator.email = email
        operator.role = role
        if password:
            operator.password = make_password(password)
        operator.save()

        messages.success(request, f"Operator details for '{name}' successfully updated.")

    return redirect('admin_dashboard')


@admin_required
def delete_operator_view(request, operator_id):
    """
    Admin Sub-action: Physically deletes a system operator (strictly allowed, unlike customers).
    """
    operator = get_object_or_404(User, pk=operator_id)
    
    # Do not allow self-deletion
    if operator.user_id == request.operator.user_id:
        messages.error(request, "You cannot delete your own administrative session.")
        return redirect('admin_dashboard')

    if request.method == 'POST':
        name = operator.name
        operator.delete()
        messages.success(request, f"Operator '{name}' has been successfully deleted.")

    return redirect('admin_dashboard')


# ==========================================
# EMPLOYEE OPERATIONS VIEWS
# ==========================================

@employee_required
def employee_dashboard_view(request):
    """
    Employee View: Registers borrowers, processes repayments, activates/deactivates profiles, 
    and handles loan approvals/disbursals.
    """
    query = request.GET.get('q', '').strip()
    
    # Filter customers by search if provided
    if query:
        customers = Customer.objects.filter(
            Q(name__icontains=query) | 
            Q(phone_number__icontains=query)
        ).order_by('customer_id')
    else:
        customers = Customer.objects.all().order_by('customer_id')

    # Fetch pending loan requests
    loan_requests = LoanRequest.objects.filter(status='pending').select_related('customer').order_by('-request_id')

    context = {
        'customers': customers,
        'loan_requests': loan_requests,
        'query': query
    }
    return render(request, 'fintech_app/employee_dashboard.html', context)


@employee_required
def register_customer_view(request):
    """
    Employee Sub-action: Processes customer KYC profile creation.
    """
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        password = request.POST.get('password', '')
        identity_card_tracking = request.POST.get('identity_card_tracking', '').strip()
        place_of_living = request.POST.get('place_of_living', '').strip()
        occupation = request.POST.get('occupation', '').strip()
        dependent_name = request.POST.get('dependent_name', '').strip()
        dependent_phone_number = request.POST.get('dependent_phone_number', '').strip()
        monthly_interest_rate_str = request.POST.get('monthly_interest_rate', '2.00')

        # validation for Aadhar card length (12 digits)
        if not identity_card_tracking.isdigit() or len(identity_card_tracking) != 12:
            messages.error(request, "Error: Aadhar Card number must be exactly 12 numeric digits.")
            return redirect('employee_dashboard')

        if Customer.objects.filter(phone_number=phone_number).exists():
            messages.error(request, "Error: A customer with this phone number is already registered.")
            return redirect('employee_dashboard')

        if Customer.objects.filter(identity_card_tracking=identity_card_tracking).exists():
            messages.error(request, "Error: A customer with this Aadhar Card number is already registered.")
            return redirect('employee_dashboard')

        try:
            rate = Decimal(monthly_interest_rate_str)
        except (ValueError, TypeError):
            rate = Decimal('2.00')

        try:
            Customer.objects.create(
                name=name,
                phone_number=phone_number,
                password=make_password(password),
                identity_card_tracking=identity_card_tracking,
                place_of_living=place_of_living,
                occupation=occupation,
                dependent_name=dependent_name,
                dependent_phone_number=dependent_phone_number,
                monthly_interest_rate=rate,
                created_by=request.operator
            )
            messages.success(request, f"Borrower KYC completed. Customer '{name}' successfully registered.")
        except ValidationError as e:
            messages.error(request, f"Validation Error: {e.message}")
        except Exception as e:
            messages.error(request, f"System Error: {str(e)}")

    return redirect('employee_dashboard')


@employee_required
def toggle_customer_status_view(request, customer_id):
    """
    Employee Sub-action: Soft-deletion/Deactivation trigger for borrower profiles.
    """
    customer = get_object_or_404(Customer, pk=customer_id)

    if request.method == 'POST':
        if customer.status == 'active':
            customer.status = 'inactive'
            messages.warning(request, f"Borrower '{customer.name}' account deactivated (soft-deleted).")
        else:
            customer.status = 'active'
            messages.success(request, f"Borrower '{customer.name}' account reactivated.")
        customer.save()

    return redirect('employee_dashboard')


@employee_required
def record_repayment_view(request, customer_id):
    """
    Employee Sub-action: Collects payment and runs the amortization logic.
    """
    customer = get_object_or_404(Customer, pk=customer_id)

    if request.method == 'POST':
        amount_str = request.POST.get('amount', '').strip()
        payment_mode = request.POST.get('payment_mode', 'cash')

        try:
            amount = Decimal(amount_str)
        except (ValueError, TypeError):
            messages.error(request, "Error: Invalid payment amount.")
            return redirect('employee_dashboard')

        try:
            tx = record_repayment(request.operator, customer, amount, payment_mode)
            messages.success(
                request, 
                f"Repayment of ₹{amount} successfully posted for '{customer.name}'. Ledger Ref: #TX{tx.transaction_id}"
            )
        except ValidationError as e:
            messages.error(request, f"Operation Denied: {e.message}")
        except Exception as e:
            messages.error(request, f"Internal Error: {str(e)}")

    return redirect('employee_dashboard')


@employee_required
def process_loan_request_view(request, request_id):
    """
    Employee Sub-action: Disburses or rejects pending borrower loan requests.
    """
    loan_request = get_object_or_404(LoanRequest, pk=request_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        payment_mode = request.POST.get('payment_mode', 'bank_transfer')

        if action == 'approve':
            try:
                tx = disburse_loan(request.operator, loan_request, payment_mode)
                messages.success(
                    request, 
                    f"Loan of ₹{loan_request.requested_amount} disbursed to '{loan_request.customer.name}'. Ledger Ref: #TX{tx.transaction_id}"
                )
            except ValidationError as e:
                messages.error(request, f"Operation Denied: {e.message}")
            except Exception as e:
                messages.error(request, f"Internal Error: {str(e)}")

        elif action == 'reject':
            if loan_request.status != 'pending':
                messages.error(request, "This loan request has already been processed.")
            else:
                loan_request.status = 'rejected'
                loan_request.save()
                messages.warning(request, f"Loan request #{loan_request.request_id} rejected.")
        else:
            messages.error(request, "Invalid workflow command.")

    return redirect('employee_dashboard')


# ==========================================
# CUSTOMER PORTAL VIEWS
# ==========================================

@customer_required
def customer_dashboard_view(request):
    """
    Customer View: Displays individual balances, personal transaction history, 
    and lets them request loans or change passwords.
    """
    loan_requests = LoanRequest.objects.filter(customer=request.customer).order_by('-request_id')
    transactions = Transaction.objects.filter(customer=request.customer).select_related('processed_by').order_by('-created_at')

    context = {
        'loan_requests': loan_requests,
        'transactions': transactions
    }
    return render(request, 'fintech_app/customer_dashboard.html', context)


@customer_required
def customer_loan_request_view(request):
    """
    Customer Sub-action: Submits a new loan request.
    """
    if request.method == 'POST':
        amount_str = request.POST.get('amount', '').strip()

        try:
            amount = Decimal(amount_str)
        except (ValueError, TypeError):
            messages.error(request, "Error: Invalid loan amount.")
            return redirect('customer_dashboard')

        if amount <= Decimal('0.00'):
            messages.error(request, "Error: Loan amount must be greater than zero.")
            return redirect('customer_dashboard')

        # Check for outstanding pending request to prevent request spam
        if LoanRequest.objects.filter(customer=request.customer, status='pending').exists():
            messages.error(request, "You already have a pending loan request under review.")
            return redirect('customer_dashboard')

        LoanRequest.objects.create(
            customer=request.customer,
            requested_amount=amount,
            status='pending'
        )
        messages.success(request, f"Loan request for ₹{amount} submitted successfully. Pending operator review.")

    return redirect('customer_dashboard')


@customer_required
def customer_change_password_view(request):
    """
    Customer Sub-action: Updates login credentials.
    """
    if request.method == 'POST':
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not current_password or not new_password or not confirm_password:
            messages.error(request, "All fields are required to update password.")
            return redirect('customer_dashboard')

        if new_password != confirm_password:
            messages.error(request, "New password confirmation does not match.")
            return redirect('customer_dashboard')

        customer = request.customer
        if check_password(current_password, customer.password):
            customer.password = make_password(new_password)
            customer.save()
            messages.success(request, "Password successfully updated.")
        else:
            messages.error(request, "Incorrect current password.")

    return redirect('customer_dashboard')
