# models/users.py
import re

class Student:
    """Base class for all MNIT students."""
    def __init__(self, student_id, mnit_email, password_hash, wallet_balance=0.0,
                 total_earnings=0.0, is_blocked=False, created_at=None,
                 full_name=None, mobile_number=None):
        self.student_id = student_id
        self._set_email(mnit_email)
        self.password_hash = password_hash
        self.wallet_balance = float(wallet_balance)
        self.total_earnings = float(total_earnings)
        self.is_blocked = is_blocked
        self.created_at = created_at
        self.full_name = full_name
        self.mobile_number = mobile_number

    def _set_email(self, email):
        if not re.match(r"^[a-zA-Z0-9._%+-]+@mnit\.ac\.in$", email):
            raise ValueError("Invalid email: Must be a valid @mnit.ac.in address.")
        self.mnit_email = email

    def recharge_wallet(self, amount):
        if amount <= 0:
            raise ValueError("Recharge amount must be greater than zero.")
        self.wallet_balance = round(self.wallet_balance + float(amount), 2)
        return self.wallet_balance


class Provider(Student):
    """A student who registers their own cycle for others to rent."""
    def add_earnings(self, amount):
        self.total_earnings = round(self.total_earnings + float(amount), 2)
        self.wallet_balance = round(self.wallet_balance + float(amount), 2)


class Renter(Student):
    """A student who is actively renting a cycle."""
    def can_rent(self, minimum_balance=20.0):
        return (not self.is_blocked) and (self.wallet_balance >= minimum_balance)

    def deduct_fare(self, amount):
        if self.wallet_balance < amount:
            raise ValueError("Insufficient funds. Please recharge wallet.")
        self.wallet_balance = round(self.wallet_balance - float(amount), 2)


class Admin:
    def __init__(self, admin_id, admin_email, password_hash):
        self.admin_id = admin_id
        self.admin_email = admin_email
        self.password_hash = password_hash