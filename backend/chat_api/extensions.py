from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager

db = SQLAlchemy()
bcrypt = Bcrypt()
jwt = JWTManager()

# BigInteger on PostgreSQL, Integer on SQLite so AUTOINCREMENT works in tests.
BIGINT_ID = db.BigInteger().with_variant(db.Integer, "sqlite")
