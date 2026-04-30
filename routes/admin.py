from datetime import date
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import User, Book, Transaction, Fine, Category

admin_bp = Blueprint("admin", __name__)


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin access required.", "danger")
            return redirect(url_for("books.list_books"))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    from routes.transactions import _update_overdue_statuses
    _update_overdue_statuses()

    total_books = Book.query.count()
    total_users = User.query.filter_by(role="user").count()
    total_categories = Category.query.count()
    active_issues = Transaction.query.filter(
        Transaction.status.in_(["issued", "overdue"])
    ).count()
    overdue_count = Transaction.query.filter_by(status="overdue").count()
    total_fines = db.session.query(db.func.sum(Fine.amount)).scalar() or 0
    unpaid_fines = (
        db.session.query(db.func.sum(Fine.amount))
        .filter_by(paid=False)
        .scalar()
        or 0
    )

    recent_transactions = (
        Transaction.query.order_by(Transaction.issue_date.desc()).limit(10).all()
    )

    return render_template(
        "admin/dashboard.html",
        total_books=total_books,
        total_users=total_users,
        total_categories=total_categories,
        active_issues=active_issues,
        overdue_count=overdue_count,
        total_fines=total_fines,
        unpaid_fines=unpaid_fines,
        recent_transactions=recent_transactions,
    )


@admin_bp.route("/users")
@login_required
@admin_required
def users():
    q = request.args.get("q", "").strip()
    users_query = User.query.filter_by(role="user")
    if q:
        users_query = users_query.filter(
            db.or_(User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%"))
        )
    all_users = users_query.order_by(User.name).all()
    return render_template("admin/users.html", users=all_users, q=q)


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        flash("Cannot delete an admin account.", "danger")
        return redirect(url_for("admin.users"))
    active = Transaction.query.filter_by(user_id=user_id, status="issued").count()
    if active:
        flash("Cannot delete a user with active book issues.", "danger")
        return redirect(url_for("admin.users"))
    db.session.delete(user)
    db.session.commit()
    flash(f"User {user.name} deleted.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        flash("Cannot edit an admin account from here.", "warning")
        return redirect(url_for("admin.users"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip() or None
        address = request.form.get("address", "").strip() or None

        if not name:
            flash("Name cannot be empty.", "danger")
        else:
            user.name = name
            user.mobile = mobile
            user.address = address
            db.session.commit()
            flash(f"User {user.name} updated successfully.", "success")
            return redirect(url_for("admin.users"))

    return render_template("admin/edit_user.html", user=user)


@admin_bp.route("/fines")
@login_required
@admin_required
def fines():
    unpaid = (
        Fine.query.filter_by(paid=False)
        .join(Transaction)
        .order_by(Fine.created_at.desc())
        .all()
    )
    paid = (
        Fine.query.filter_by(paid=True)
        .join(Transaction)
        .order_by(Fine.created_at.desc())
        .limit(30)
        .all()
    )
    return render_template("admin/fines.html", unpaid=unpaid, paid=paid)


@admin_bp.route("/fines/<int:fine_id>/pay", methods=["POST"])
@login_required
@admin_required
def mark_fine_paid(fine_id):
    fine = Fine.query.get_or_404(fine_id)
    fine.paid = True
    db.session.commit()
    flash("Fine marked as paid.", "success")
    return redirect(url_for("admin.fines"))


@admin_bp.route("/transactions")
@login_required
@admin_required
def all_transactions():
    from routes.transactions import _update_overdue_statuses
    _update_overdue_statuses()
    status_filter = request.args.get("status", "")
    q = Transaction.query
    if status_filter:
        q = q.filter_by(status=status_filter)
    transactions = q.order_by(Transaction.issue_date.desc()).all()
    return render_template(
        "admin/transactions.html",
        transactions=transactions,
        status_filter=status_filter,
    )


# ── Categories ──────────────────────────────────────────────────────────────

@admin_bp.route("/categories")
@login_required
@admin_required
def categories():
    all_cats = Category.query.order_by(Category.name).all()
    # build a count map: category_name -> number of books
    book_counts = {
        row[0]: row[1]
        for row in db.session.query(Book.category, db.func.count(Book.id))
        .group_by(Book.category)
        .all()
    }
    return render_template("admin/categories.html", categories=all_cats, book_counts=book_counts)


@admin_bp.route("/categories/add", methods=["POST"])
@login_required
@admin_required
def add_category():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip() or None
    if not name:
        flash("Category name is required.", "danger")
    elif Category.query.filter_by(name=name).first():
        flash(f'Category "{name}" already exists.', "warning")
    else:
        db.session.add(Category(name=name, description=description))
        db.session.commit()
        flash(f'Category "{name}" added.', "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/categories/<int:cat_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_category(cat_id):
    cat = Category.query.get_or_404(cat_id)
    in_use = Book.query.filter_by(category=cat.name).first()
    if in_use:
        flash(f'Cannot delete "{cat.name}" — it is used by one or more books.', "danger")
    else:
        db.session.delete(cat)
        db.session.commit()
        flash(f'Category "{cat.name}" deleted.', "success")
    return redirect(url_for("admin.categories"))


# ── Defaulters ───────────────────────────────────────────────────────────────

@admin_bp.route("/defaulters")
@login_required
@admin_required
def defaulters():
    from routes.transactions import _update_overdue_statuses
    _update_overdue_statuses()
    overdue_txns = (
        Transaction.query.filter_by(status="overdue")
        .order_by(Transaction.due_date)
        .all()
    )
    return render_template("admin/defaulters.html", overdue_txns=overdue_txns)


# ── Admin Issue Book ─────────────────────────────────────────────────────────

@admin_bp.route("/issue-book", methods=["GET", "POST"])
@login_required
@admin_required
def admin_issue_book():
    from datetime import timedelta
    from models import Transaction
    from config import Config

    users = User.query.filter_by(role="user").order_by(User.name).all()
    books = Book.query.filter(Book.available_copies > 0).order_by(Book.title).all()

    if request.method == "POST":
        user_id = request.form.get("user_id", type=int)
        book_id = request.form.get("book_id", type=int)

        user = User.query.get(user_id)
        book = Book.query.get(book_id)

        error = None
        if not user or not book:
            error = "Invalid user or book selected."
        elif book.available_copies < 1:
            error = f'"{book.title}" is not available.'
        elif Transaction.query.filter_by(user_id=user_id, book_id=book_id, status="issued").first():
            error = f"{user.name} already has this book issued."

        if error:
            flash(error, "danger")
        else:
            from datetime import date, timedelta
            due = date.today() + timedelta(days=Config.LOAN_PERIOD_DAYS)
            txn = Transaction(
                user_id=user_id,
                book_id=book_id,
                issue_date=date.today(),
                due_date=due,
                status="issued",
            )
            book.available_copies -= 1
            db.session.add(txn)
            db.session.commit()
            flash(
                f'"{book.title}" issued to {user.name}. Due: {due.strftime("%d %b %Y")}.',
                "success",
            )
            return redirect(url_for("admin.admin_issue_book"))

    return render_template("admin/issue_book.html", users=users, books=books)
