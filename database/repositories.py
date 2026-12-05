# database/repositories.py
from database.db_connection import get_db_cursor
from models.cycles import CycleStand, Cycle
from models.users import Student, Provider, Renter, Admin
from models.transactions import RentalTransaction


class UserRepository:
    @staticmethod
    def create_student(mnit_email, password_hash):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """INSERT INTO users (mnit_email, password_hash)
                   VALUES (%s, %s) RETURNING *""",
                (mnit_email, password_hash)
            )
            return Student(**cur.fetchone())

    @staticmethod
    def get_by_email(mnit_email, cls=Student):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM users WHERE mnit_email = %s", (mnit_email,))
            row = cur.fetchone()
            return cls(**row) if row else None

    @staticmethod
    def get_by_id(student_id, cls=Student):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM users WHERE student_id = %s", (student_id,))
            row = cur.fetchone()
            return cls(**row) if row else None

    @staticmethod
    def update_profile(student_id, full_name, mobile_number):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """UPDATE users
                   SET full_name = %s, mobile_number = %s
                   WHERE student_id = %s RETURNING *""",
                (full_name, mobile_number, student_id)
            )
            row = cur.fetchone()
            return Student(**row) if row else None

    @staticmethod
    def update_balances(user: Student):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """UPDATE users
                   SET wallet_balance = %s, total_earnings = %s
                   WHERE student_id = %s""",
                (user.wallet_balance, user.total_earnings, user.student_id)
            )

    @staticmethod
    def set_blocked(student_id, is_blocked: bool):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE users SET is_blocked = %s WHERE student_id = %s",
                (is_blocked, student_id)
            )
            
    @staticmethod
    def update_password(student_id, password_hash):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE student_id = %s",
                (password_hash, student_id)
            )

    @staticmethod
    def get_all_with_stats():
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT u.student_id, u.mnit_email, u.full_name, u.mobile_number,
                          u.wallet_balance, u.total_earnings, u.is_blocked, u.created_at,
                          COUNT(c.cycle_id) AS cycle_count
                   FROM users u
                   LEFT JOIN cycles c ON c.owner_id = u.student_id
                   GROUP BY u.student_id
                   ORDER BY u.student_id ASC"""
            )
            return cur.fetchall()


class AdminRepository:
    @staticmethod
    def get_by_email(admin_email):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM admins WHERE admin_email = %s", (admin_email,))
            row = cur.fetchone()
            return Admin(**row) if row else None


class StandRepository:
    @staticmethod
    def get_all():
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM cycle_stands ORDER BY stand_id")
            return [CycleStand(**row) for row in cur.fetchall()]

    @staticmethod
    def get_by_id(stand_id):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM cycle_stands WHERE stand_id = %s", (stand_id,))
            row = cur.fetchone()
            return CycleStand(**row) if row else None

    @staticmethod
    def update_inventory(stand: CycleStand):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE cycle_stands SET current_inventory = %s WHERE stand_id = %s",
                (stand.current_inventory, stand.stand_id)
            )

    @staticmethod
    def create_stand(location_name, max_capacity, lat, lng):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """INSERT INTO cycle_stands (location_name, max_capacity, current_inventory, lat, lng)
                   VALUES (%s, %s, 0, %s, %s) RETURNING *""",
                (location_name, max_capacity, lat, lng)
            )
            return CycleStand(**cur.fetchone())
        
    @staticmethod
    def update_stand(stand_id, location_name, max_capacity, lat, lng):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """UPDATE cycle_stands
                   SET location_name = %s, max_capacity = %s, lat = %s, lng = %s
                   WHERE stand_id = %s AND current_inventory <= %s
                   RETURNING *""",
                (location_name, max_capacity, lat, lng, stand_id, max_capacity)
            )
            row = cur.fetchone()
            return CycleStand(**row) if row else None

    @staticmethod
    def delete_stand(stand_id):
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM cycle_stands WHERE stand_id = %s", (stand_id,))


class CycleRepository:
    @staticmethod
    def create_cycle(owner_id, stand_id, model_name=None, frame_tag=None):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """INSERT INTO cycles (owner_id, stand_id, status, model_name, frame_tag)
                   VALUES (%s, %s, 'Available', %s, %s) RETURNING *""",
                (owner_id, stand_id, model_name or None, frame_tag or None)
            )
            return Cycle(**cur.fetchone())

    @staticmethod
    def get_by_id(cycle_id):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM cycles WHERE cycle_id = %s", (cycle_id,))
            row = cur.fetchone()
            return Cycle(**row) if row else None

    @staticmethod
    def get_available_at_stand(stand_id):
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT * FROM cycles WHERE stand_id = %s AND status = 'Available' ORDER BY cycle_id",
                (stand_id,)
            )
            return [Cycle(**row) for row in cur.fetchall()]

    @staticmethod
    def get_by_owner(owner_id):
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM cycles WHERE owner_id = %s ORDER BY cycle_id", (owner_id,))
            return [Cycle(**row) for row in cur.fetchall()]

    @staticmethod
    def update_cycle(cycle: Cycle):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """UPDATE cycles
                   SET status = %s, stand_id = %s, damage_note = %s
                   WHERE cycle_id = %s""",
                (cycle.status, cycle.stand_id, cycle.damage_note, cycle.cycle_id)
            )

    @staticmethod
    def delete_cycle(cycle_id):
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM cycles WHERE cycle_id = %s", (cycle_id,))
            
    @staticmethod
    def get_all_admin_view():
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT c.cycle_id, c.owner_id, c.stand_id, c.status,
                          c.model_name, c.frame_tag, c.damage_note,
                          u.mnit_email AS owner_email,
                          s.location_name AS stand_name
                   FROM cycles c
                   LEFT JOIN users u ON u.student_id = c.owner_id
                   LEFT JOIN cycle_stands s ON s.stand_id = c.stand_id
                   ORDER BY (c.status = 'Maintenance') DESC, c.cycle_id ASC"""
            )
            return cur.fetchall()


class TransactionRepository:
    @staticmethod
    def create_transaction(renter_id, cycle_id, pickup_stand_id):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """INSERT INTO rental_transactions (renter_id, cycle_id, pickup_stand_id, start_time)
                   VALUES (%s, %s, %s, (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')) RETURNING *""",
                (renter_id, cycle_id, pickup_stand_id)
            )
            return RentalTransaction(**cur.fetchone())

    @staticmethod
    def get_active_by_renter(renter_id):
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT * FROM rental_transactions
                   WHERE renter_id = %s AND status = 'Ongoing'
                   ORDER BY start_time DESC LIMIT 1""",
                (renter_id,)
            )
            row = cur.fetchone()
            return RentalTransaction(**row) if row else None

    @staticmethod
    def complete_transaction(tx: RentalTransaction):
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """UPDATE rental_transactions
                   SET dropoff_stand_id = %s,
                       end_time = %s,
                       cost = %s,
                       status = %s,
                       damage_reported = %s,
                       damage_note = %s
                   WHERE transaction_id = %s""",
                (
                    tx.dropoff_stand_id, tx.end_time, tx.cost,
                    tx.status, tx.damage_reported, tx.damage_note,
                    tx.transaction_id
                )
            )

    @staticmethod
    def get_history_by_renter(renter_id, limit=25):
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT t.transaction_id, t.cycle_id, t.start_time, t.end_time,
                          t.cost, t.status, t.damage_reported, t.damage_note,
                          c.model_name,
                          ps.location_name AS pickup_stand,
                          ds.location_name AS dropoff_stand
                   FROM rental_transactions t
                   LEFT JOIN cycles c ON c.cycle_id = t.cycle_id
                   LEFT JOIN cycle_stands ps ON ps.stand_id = t.pickup_stand_id
                   LEFT JOIN cycle_stands ds ON ds.stand_id = t.dropoff_stand_id
                   WHERE t.renter_id = %s
                   ORDER BY t.start_time DESC
                   LIMIT %s""",
                (renter_id, limit)
            )
            return cur.fetchall()

    @staticmethod
    def get_rides_for_provider(owner_id, limit=30):
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT t.transaction_id, t.cycle_id, t.start_time, t.end_time,
                          t.cost, t.status, t.damage_reported, t.damage_note,
                          c.model_name, c.frame_tag,
                          ps.location_name AS pickup_stand,
                          ds.location_name AS dropoff_stand
                   FROM rental_transactions t
                   JOIN cycles c ON c.cycle_id = t.cycle_id
                   LEFT JOIN cycle_stands ps ON ps.stand_id = t.pickup_stand_id
                   LEFT JOIN cycle_stands ds ON ds.stand_id = t.dropoff_stand_id
                   WHERE c.owner_id = %s
                   ORDER BY t.start_time DESC
                   LIMIT %s""",
                (owner_id, limit)
            )
            return cur.fetchall()
        