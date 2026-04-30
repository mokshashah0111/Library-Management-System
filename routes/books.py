from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import Book, Category

books_bp = Blueprint("books", __name__)


@books_bp.route("/")
def list_books():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    availability = request.args.get("availability", "").strip()

    books_query = Book.query

    if query:
        like = f"%{query}%"
        books_query = books_query.filter(
            db.or_(
                Book.title.ilike(like),
                Book.author.ilike(like),
                Book.isbn.ilike(like),
            )
        )

    if category:
        books_query = books_query.filter(Book.category.ilike(f"%{category}%"))

    if availability == "available":
        books_query = books_query.filter(Book.available_copies > 0)
    elif availability == "unavailable":
        books_query = books_query.filter(Book.available_copies == 0)

    books = books_query.order_by(Book.title).all()
    categories = Category.query.order_by(Category.name).all()
    category_names = [c.name for c in categories]

    return render_template(
        "books/list.html",
        books=books,
        categories=category_names,
        query=query,
        selected_category=category,
        selected_availability=availability,
    )


@books_bp.route("/<int:book_id>")
def detail(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template("books/detail.html", book=book)


@books_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_book():
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("books.list_books"))

    categories = Category.query.order_by(Category.name).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category = request.form.get("category", "").strip()
        isbn = request.form.get("isbn", "").strip() or None
        total_copies = int(request.form.get("total_copies", 1))
        description = request.form.get("description", "").strip() or None
        published_year = request.form.get("published_year", "").strip()
        published_year = int(published_year) if published_year.isdigit() else None

        error = None
        if not title:
            error = "Title is required."
        elif not author:
            error = "Author is required."
        elif not category:
            error = "Category is required."
        elif isbn and Book.query.filter_by(isbn=isbn).first():
            error = "A book with that ISBN already exists."

        if error:
            flash(error, "danger")
        else:
            book = Book(
                title=title,
                author=author,
                category=category,
                isbn=isbn,
                total_copies=total_copies,
                available_copies=total_copies,
                description=description,
                published_year=published_year,
            )
            db.session.add(book)
            db.session.commit()
            flash(f'Book "{title}" added successfully.', "success")
            return redirect(url_for("books.detail", book_id=book.id))

    return render_template("books/form.html", book=None, action="Add", categories=categories)


@books_bp.route("/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def edit_book(book_id):
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("books.list_books"))

    book = Book.query.get_or_404(book_id)
    categories = Category.query.order_by(Category.name).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category = request.form.get("category", "").strip()
        isbn = request.form.get("isbn", "").strip() or None
        total_copies = int(request.form.get("total_copies", book.total_copies))
        description = request.form.get("description", "").strip() or None
        published_year = request.form.get("published_year", "").strip()
        published_year = int(published_year) if published_year.isdigit() else None

        issued_copies = book.total_copies - book.available_copies
        new_available = total_copies - issued_copies

        error = None
        if not title:
            error = "Title is required."
        elif not author:
            error = "Author is required."
        elif not category:
            error = "Category is required."
        elif new_available < 0:
            error = f"Cannot reduce total copies below the number currently issued ({issued_copies})."
        elif isbn and Book.query.filter(Book.isbn == isbn, Book.id != book_id).first():
            error = "Another book with that ISBN already exists."

        if error:
            flash(error, "danger")
        else:
            book.title = title
            book.author = author
            book.category = category
            book.isbn = isbn
            book.total_copies = total_copies
            book.available_copies = new_available
            book.description = description
            book.published_year = published_year
            db.session.commit()
            flash(f'Book "{title}" updated successfully.', "success")
            return redirect(url_for("books.detail", book_id=book.id))

    return render_template("books/form.html", book=book, action="Edit", categories=categories)


@books_bp.route("/<int:book_id>/delete", methods=["POST"])
@login_required
def delete_book(book_id):
    if not current_user.is_admin:
        flash("Admin access required.", "danger")
        return redirect(url_for("books.list_books"))

    book = Book.query.get_or_404(book_id)
    active = any(t.status == "issued" for t in book.transactions)
    if active:
        flash("Cannot delete a book that is currently issued to users.", "danger")
        return redirect(url_for("books.detail", book_id=book_id))

    db.session.delete(book)
    db.session.commit()
    flash(f'Book "{book.title}" deleted.', "success")
    return redirect(url_for("books.list_books"))
