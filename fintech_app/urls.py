from django.urls import path
from fintech_app import views

urlpatterns = [
    # Auth Routes
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Admin Panel & Operator CRUD
    path('admin-dashboard/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/employee/add/', views.add_operator_view, name='add_operator'),
    path('admin/employee/edit/<int:operator_id>/', views.edit_operator_view, name='edit_operator'),
    path('admin/employee/delete/<int:operator_id>/', views.delete_operator_view, name='delete_operator'),

    # Employee Panel
    path('employee-dashboard/', views.employee_dashboard_view, name='employee_dashboard'),
    path('employee/customer/register/', views.register_customer_view, name='register_customer'),
    path('employee/customer/toggle-status/<int:customer_id>/', views.toggle_customer_status_view, name='toggle_customer_status'),
    path('employee/repayment/<int:customer_id>/', views.record_repayment_view, name='record_repayment'),
    path('employee/loan-request/process/<int:request_id>/', views.process_loan_request_view, name='process_loan_request'),

    # Customer Panel
    path('customer-dashboard/', views.customer_dashboard_view, name='customer_dashboard'),
    path('customer/loan-request/', views.customer_loan_request_view, name='customer_loan_request'),
    path('customer/change-password/', views.customer_change_password_view, name='customer_change_password'),
]
