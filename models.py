
class Payment:

    def __init__(self, name, category, amount, due_date, status, payment_id=None):
        self.id = payment_id
        self.name = name
        self.category = category
        self.amount = float(amount)
        self.due_date = due_date
        self.status = status

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "amount": self.amount,
            "due_date": self.due_date,
            "status": self.status
        }

    @staticmethod
    def from_row(row):
        return Payment(
            row["name"],
            row["category"],
            row["amount"],
            row["due_date"],
            row["status"],
            row["id"]
        )

    def is_large(self, limit):
        return self.amount > limit
