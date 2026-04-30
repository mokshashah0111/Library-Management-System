from flask import Flask
from config import Config
from extensions import db, login_manager
from models import User


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from routes.auth import auth_bp
    from routes.books import books_bp
    from routes.transactions import transactions_bp
    from routes.admin import admin_bp

    app.register_blueprint(auth_bp, url_prefix=
    "/auth")
    app.register_blueprint(books_bp, url_prefix="/books")
    app.register_blueprint(transactions_bp, url_prefix="/transactions")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    from flask import redirect, url_for
    @app.route("/")
    def index():
        return redirect(url_for("books.list_books"))

    with app.app_context():
        db.create_all()
        _seed_admin(app)
        _seed_demo_data()

    return app


def _seed_admin(app):
    """Create a default admin account if none exists."""
    from models import User
    from werkzeug.security import generate_password_hash
    if not User.query.filter_by(role="admin").first():
        admin = User(
            name="Admin",
            email="admin@library.com",
            password=generate_password_hash("admin123"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()


def _seed_demo_data():
    """Populate demo categories and books if the library is empty."""
    from models import Category, Book
    from datetime import date

    if Category.query.first():
        return  # already seeded

    categories = [
        Category(name="Computer Science", description="Programming, algorithms, and software engineering"),
        Category(name="Mathematics",      description="Pure and applied mathematics"),
        Category(name="Physics",          description="Classical and modern physics"),
        Category(name="Literature",       description="Fiction, poetry, and literary criticism"),
        Category(name="History",          description="World and regional history"),
    ]
    db.session.add_all(categories)
    db.session.flush()

    books = [
        Book(title="Introduction to Algorithms", author="Cormen, Leiserson, Rivest, Stein",
             category="Computer Science", isbn="9780262033848",
             total_copies=3, available_copies=3,
             description="The definitive textbook on algorithms and data structures.",
             published_year=2022),
        Book(title="Clean Code", author="Robert C. Martin",
             category="Computer Science", isbn="9780132350884",
             total_copies=2, available_copies=2,
             description="A handbook of agile software craftsmanship.",
             published_year=2008),
        Book(title="The Pragmatic Programmer", author="David Thomas, Andrew Hunt",
             category="Computer Science", isbn="9780135957059",
             total_copies=2, available_copies=2,
             description="Your journey to mastery in software development.",
             published_year=2019),
        Book(title="Python Crash Course", author="Eric Matthes",
             category="Computer Science", isbn="9781593279288",
             total_copies=4, available_copies=4,
             description="A hands-on, project-based introduction to Python.",
             published_year=2023),
        Book(title="Calculus: Early Transcendentals", author="James Stewart",
             category="Mathematics", isbn="9781285741550",
             total_copies=3, available_copies=3,
             description="Comprehensive calculus textbook for science and engineering.",
             published_year=2015),
        Book(title="Linear Algebra and Its Applications", author="Gilbert Strang",
             category="Mathematics", isbn="9780030105678",
             total_copies=2, available_copies=2,
             description="Practical and theoretical treatment of linear algebra.",
             published_year=2016),
        Book(title="A Brief History of Time", author="Stephen Hawking",
             category="Physics", isbn="9780553380163",
             total_copies=3, available_copies=3,
             description="From the Big Bang to black holes — cosmology for everyone.",
             published_year=1998),
        Book(title="The Feynman Lectures on Physics", author="Richard P. Feynman",
             category="Physics", isbn="9780465023820",
             total_copies=2, available_copies=2,
             description="The legendary physics lectures by Richard Feynman.",
             published_year=2011),
        Book(title="To Kill a Mockingbird", author="Harper Lee",
             category="Literature", isbn="9780061935466",
             total_copies=3, available_copies=3,
             description="A timeless novel of racial injustice and childhood innocence.",
             published_year=2002),
        Book(title="1984", author="George Orwell",
             category="Literature", isbn="9780451524935",
             total_copies=3, available_copies=3,
             description="A dystopian vision of totalitarianism and surveillance.",
             published_year=1949),
        Book(title="Sapiens: A Brief History of Humankind", author="Yuval Noah Harari",
             category="History", isbn="9780062316097",
             total_copies=2, available_copies=2,
             description="A sweeping narrative of human history from Stone Age to present.",
             published_year=2015),
        Book(title="The Guns of August", author="Barbara Tuchman",
             category="History", isbn="9780345476098",
             total_copies=2, available_copies=2,
             description="A Pulitzer Prize-winning account of the outbreak of World War I.",
             published_year=2004),
    ]
    db.session.add_all(books)
    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
