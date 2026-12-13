import os

# This machine's Application Control policy blocks SQLAlchemy's compiled (Cython) modules.
# SQLAlchemy's supported pure-Python mode avoids loading them. Must be set before SQLAlchemy
# is imported; scripts that import SQLAlchemy first (alembic) need it in the environment.
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")
