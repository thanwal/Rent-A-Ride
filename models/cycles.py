# models/cycles.py

class Cycle:
    def __init__(self, cycle_id, owner_id=None, stand_id=None, status="Available",
                 model_name=None, frame_tag=None, damage_note=None):
        self.cycle_id = cycle_id
        self.owner_id = owner_id
        self.stand_id = stand_id
        self.status = status
        self.model_name = model_name
        self.frame_tag = frame_tag
        self.damage_note = damage_note

    def update_status(self, new_status, new_stand_id=None, damage_note=None):
        valid_statuses = ["Available", "In_Transit", "Maintenance", "Owner_Use"]
        if new_status not in valid_statuses:
            raise ValueError(f"Invalid status. Must be one of {valid_statuses}")
        self.status = new_status
        self.stand_id = new_stand_id
        self.damage_note = damage_note


class CycleStand:
    def __init__(self, stand_id, location_name, max_capacity, lat, lng, current_inventory=0):
        self.stand_id = stand_id
        self.location_name = location_name
        self.max_capacity = max_capacity
        self.current_inventory = current_inventory
        self.lat = lat
        self.lng = lng

    def is_full(self):
        return self.current_inventory >= self.max_capacity

    def is_empty(self):
        return self.current_inventory == 0

    def add_cycle(self):
        if self.is_full():
            raise Exception(f"{self.location_name} stand is currently full.")
        self.current_inventory += 1
        return True

    def remove_cycle(self):
        if self.is_empty():
            raise Exception(f"No cycles available at {self.location_name} stand.")
        self.current_inventory -= 1
        return True