from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from fintech_app.models import User

class Command(BaseCommand):
    help = 'Seeds initial admin and employee operators with secure hashed passwords.'

    def handle(self, *args, **options):
        # Seed Admin Operator
        admin_email = 'admin@ad.sca.in'
        admin_user, created = User.objects.get_or_create(
            email=admin_email,
            defaults={
                'name': 'System Administrator',
                'password': make_password('qwerty'),
                'role': 'admin'
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Successfully seeded admin: {admin_email}"))
        else:
            # If exists but password or role needs sync, we can update or warn
            self.stdout.write(self.style.WARNING(f"Admin operator already exists: {admin_email}"))

        # Seed Employee Operator
        emp_email = 'emp1@em.sca.in'
        emp_user, created = User.objects.get_or_create(
            email=emp_email,
            defaults={
                'name': 'Employee One',
                'password': make_password('qwerty'),
                'role': 'employee'
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Successfully seeded employee: {emp_email}"))
        else:
            self.stdout.write(self.style.WARNING(f"Employee operator already exists: {emp_email}"))
