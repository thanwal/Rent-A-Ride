# models/transactions.py
from datetime import datetime, timezone


def utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class RentalTransaction:
    def __init__(self, transaction_id, renter_id, cycle_id, pickup_stand_id,
                 dropoff_stand_id=None, start_time=None, end_time=None,
                 cost=0.0, status="Ongoing", damage_reported=False, damage_note=None):
        self.transaction_id = transaction_id
        self.renter_id = renter_id
        self.cycle_id = cycle_id
        self.pickup_stand_id = pickup_stand_id
        self.dropoff_stand_id = dropoff_stand_id
        self.start_time = start_time or utc_now_naive()
        self.end_time = end_time
        self.cost = float(cost)
        self.status = status
        self.damage_reported = bool(damage_reported)
        self.damage_note = damage_note

    def end_transaction(self, dropoff_stand_id, damage_reported=False, damage_note=None):
        if self.status != "Ongoing":
            raise ValueError("Transaction is already completed.")
        self.dropoff_stand_id = dropoff_stand_id
        self.end_time = utc_now_naive()
        self.status = "Completed"
        self.damage_reported = bool(damage_reported)
        self.damage_note = damage_note if damage_reported else None

    @staticmethod
    def estimate_fare(start_time, end_time=None, first_hour_fee=20.0, extra_hour_rate=10.0):
        start_dt = start_time.astimezone(timezone.utc).replace(tzinfo=None) if start_time.tzinfo else start_time
        if end_time is None:
            end_dt = utc_now_naive()
        else:
            end_dt = end_time.astimezone(timezone.utc).replace(tzinfo=None) if end_time.tzinfo else end_time

        hours = max(0.0, (end_dt - start_dt).total_seconds() / 3600.0)
        if hours <= 1.0:
            return round(first_hour_fee, 2)
        return round(first_hour_fee + ((hours - 1.0) * extra_hour_rate), 2)

    def calculate_fare(self, first_hour_fee=20.0, extra_hour_rate=10.0):
        if not self.end_time:
            raise ValueError("Cannot calculate fare: Transaction not ended.")
        self.cost = self.estimate_fare(self.start_time, self.end_time, first_hour_fee, extra_hour_rate)
        return self.cost