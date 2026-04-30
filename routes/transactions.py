from datetime import date, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import Book, Transaction, Fine
from config import Config

transactions_bp = Blueprint("transactions", __name__)


@transactions_bp.route("/issue/<int:book_id>", methods=["POST"])
@login_required
def issue_book(book_id):
    book = Book.query.get_or_404(book_id)

    if not book.is_available:
        flash("This book is currently not available.", "warning")
        return redirect(url_for("books.detail", book_id=book_id))

    already_issued = Transaction.query.filter_by(
        user_id=current_user.id, book_id=book_id, status="issued"
    ).first()
    if already_issued:
        flash("You already have this book issued.", "warning")
        return redirect(url_for("books.detail", book_id=book_id))

    due = date.today() + timedelta(days=Config.LOAN_PERIOD_DAYS)
    txn = Transaction(
        user_id=current_user.id,
        book_id=book_id,
        issue_date=date.today(),
        due_date=due,
        status="issued",
    )
    book.available_copies -= 1
    db.session.add(txn)
    db.session.commit()
    return redirect(url_for("transactions.issue_receipt", txn_id=txn.id))


@transactions_bp.route("/receipt/issue/<int:txn_id>")
@login_required
def issue_receipt(txn_id):
    txn = Transaction.query.get_or_404(txn_id)
    if txn.user_id != current_user.id and not current_user.is_admin:
        flash("Unauthorized.", "danger")
        return redirect(url_for("transactions.my_books"))
    return render_template("transactions/issue_receipt.html", txn=txn)


@transactions_bp.route("/return/<int:txn_id>", methods=["POST"])
@login_required
def return_book(txn_id):
    txn = Transaction.query.get_or_404(txn_id)

    if txn.user_id != current_user.id and not current_user.is_admin:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("transactions.my_books"))

    if txn.status == "returned":
        flash("This book has already been returned.", "info")
        return redirect(url_for("transactions.my_books"))

    txn.return_date = date.today()
    txn.status = "returned"
    txn.book.available_copies += 1

    fine_amount = txn.calculated_fine
    fine = None
    if fine_amount > 0:
        fine = Fine(transaction_id=txn.id, amount=fine_amount, paid=False)
        db.session.add(fine)

    db.session.commit()
    return redirect(url_for("transactions.return_receipt", txn_id=txn.id))


@transactions_bp.route("/receipt/return/<int:txn_id>")
@login_required
def return_receipt(txn_id):
    txn = Transaction.query.get_or_404(txn_id)
    if txn.user_id != current_user.id and not current_user.is_admin:
        flash("Unauthorized.", "danger")
        return redirect(url_for("transactions.my_books"))
    return render_template("transactions/return_receipt.html", txn=txn)


@transactions_bp.route("/my-books")
@login_required
def my_books():
    _update_overdue_statuses(current_user.id)
    active = (
        Transaction.query.filter_by(user_id=current_user.id, status="issued")
        .order_by(Transaction.due_date)
        .all()
    )
    overdue = (
        Transaction.query.filter_by(user_id=current_user.id, status="overdue")
        .order_by(Transaction.due_date)
        .all()
    )
    history = (
        Transaction.query.filter_by(user_id=current_user.id, status="returned")
        .order_by(Transaction.return_date.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "transactions/my_books.html",
        active=active,
        overdue=overdue,
        history=history,
    )


def _update_overdue_statuses(user_id=None):
    """Mark issued transactions as overdue if past due date."""
    q = Transaction.query.filter_by(status="issued")
    if user_id:
        q = q.filter_by(user_id=user_id)
    for txn in q.all():
        if date.today() > txn.due_date:
            txn.status = "overdue"
    db.session.commit()
