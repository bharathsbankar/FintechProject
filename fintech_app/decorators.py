from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from fintech_app.models import User, Customer

def operator_required(view_func):
    """
    Ensures the user is a logged-in System Operator (Admin or Employee).
    Sets request.operator.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        operator_id = request.session.get('operator_id')
        if not operator_id:
            messages.error(request, "Access denied. Please log in as a System Operator.")
            return redirect('login')
        try:
            request.operator = User.objects.get(pk=operator_id)
        except User.DoesNotExist:
            request.session.flush()
            messages.error(request, "Invalid operator session. Please log in again.")
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def admin_required(view_func):
    """
    Ensures the user is logged in as a System Operator with an 'admin' role.
    """
    @wraps(view_func)
    @operator_required
    def _wrapped_view(request, *args, **kwargs):
        if request.operator.role != 'admin':
            messages.error(request, "Access denied. Admin privileges required.")
            # Redirect to operator home page if they are employee, else login
            if request.operator.role == 'employee':
                return redirect('employee_dashboard')
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def employee_required(view_func):
    """
    Ensures the user is logged in as a System Operator with 'employee' or 'admin' role.
    """
    @wraps(view_func)
    @operator_required
    def _wrapped_view(request, *args, **kwargs):
        if request.operator.role not in ['employee', 'admin']:
            messages.error(request, "Access denied. Operator privileges required.")
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def customer_required(view_func):
    """
    Ensures the user is a logged-in active Customer.
    Sets request.customer.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        customer_id = request.session.get('customer_id')
        if not customer_id:
            messages.error(request, "Access denied. Please log in to your account.")
            return redirect('login')
        try:
            customer = Customer.objects.get(pk=customer_id)
            if customer.status != 'active':
                request.session.flush()
                messages.error(request, "Your account has been deactivated. Please contact support.")
                return redirect('login')
            request.customer = customer
        except Customer.DoesNotExist:
            request.session.flush()
            messages.error(request, "Invalid session. Please log in again.")
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view
