import datetime
from decimal import Decimal, ROUND_HALF_UP
from django.core.management.base import BaseCommand
from django.db import transaction
from fintech_app.models import Customer
from fintech_app.utils import add_one_month

class Command(BaseCommand):
    help = 'Simulates daily interest accrual checking and processes accounts due on the target date.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--date',
            type=str,
            help='Simulate interest accrual for a specific date in YYYY-MM-DD format (default: today).'
        )

    def handle(self, *args, **options):
        # Determine simulation date
        if options['date']:
            try:
                target_date = datetime.datetime.strptime(options['date'], '%Y-%m-%d').date()
            except ValueError:
                self.stderr.write(self.style.ERROR("Invalid date format. Use YYYY-MM-DD."))
                return
        else:
            target_date = datetime.date.today()

        self.stdout.write(f"Running interest accrual simulation for date: {target_date}")

        # Fetch active customers whose interest is due on the target date
        due_customers = Customer.objects.filter(
            status='active',
            next_interest_date=target_date
        )

        if not due_customers.exists():
            self.stdout.write(self.style.SUCCESS("No customers are due for interest accrual today."))
            return

        accrued_count = 0
        
        # Run inside atomic transaction to ensure data integrity
        with transaction.atomic():
            for customer in due_customers:
                principal = customer.outstanding_principal
                rate = customer.monthly_interest_rate
                
                # Perform interest calculation with strict Decimal precision
                interest_to_add = (principal * (rate / Decimal('100.00'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                
                old_accumulated = customer.accumulated_interest
                customer.accumulated_interest += interest_to_add
                
                # Advance next interest date by exactly 1 month
                old_date = customer.next_interest_date
                customer.next_interest_date = add_one_month(old_date)
                customer.save()
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Customer: {customer.name} ({customer.phone_number}) | "
                        f"Outstanding: {principal} | Rate: {rate}% | "
                        f"Accrued Interest: +{interest_to_add} (Old: {old_accumulated} -> New: {customer.accumulated_interest}) | "
                        f"Next Date: {old_date} -> {customer.next_interest_date}"
                    )
                )
                accrued_count += 1

        self.stdout.write(self.style.SUCCESS(f"Interest accrual completed. Processed {accrued_count} customer(s)."))
