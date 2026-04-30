from datetime import date, timedelta
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db
from config import Config


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")  # 'admin' or 'user'
    mobile = db.Column(db.String(20), nullable=True)
    address = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.Date, default=date.today)

    transactions = db.relationship("Transaction", backref="user", lazy=True)

    def set_password(self, raw_password):
        self.password = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password, raw_password)

    @property
    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<User {self.email}>"


class Book(db.Model):
    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    author = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    isbn = db.Column(db.String(20), unique=True, nullable=True)
    total_copies = db.Column(db.Integer, nullable=False, default=1)
    available_copies = db.Column(db.Integer, nullable=False, default=1)
    description = db.Column(db.Text, nullable=True)
    published_year = db.Column(db.Integer, nullable=True)
    added_on = db.Column(db.Date, default=date.today)

    transactions = db.relationship("Transaction", backref="book", lazy=True)

    @property
    def is_available(self):
        return self.available_copies > 0

    def __repr__(self):
        return f"<Book {self.title}>"


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)
    issue_date = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=False)
    return_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="issued")  # issued | returned | overdue

    fine = db.relationship("Fine", backref="transaction", uselist=False, lazy=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not self.due_date:
            self.due_date = date.today() + timedelta(days=Config.LOAN_PERIOD_DAYS)

    @property
    def is_overdue(self):
        if self.status == "returned":
            return False
        return date.today() > self.due_date

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        check_date = self.return_date if self.return_date else date.today()
        return max(0, (check_date - self.due_date).days)

    @property
    def calculated_fine(self):
        return round(self.days_overdue * Config.FINE_PER_DAY, 2)

    def __repr__(self):
        return f"<Transaction user={self.user_id} book={self.book_id} status={self.status}>"


class Fine(db.Model):
    __tablename__ = "fines"

    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transactions.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=0.0)
    paid = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.Date, default=date.today)

    def __repr__(self):
        return f"<Fine transaction={self.transaction_id} amount={self.amount} paid={self.paid}>"


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.Date, default=date.today)

    def __repr__(self):
        return f"<Category {self.name}>"
