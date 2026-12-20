"""Rebuild the database from data/: uv run -m backend.reset"""

from backend import db

if __name__ == "__main__":
    print(f"Loaded {db.reset()} claims into {db.path()}")
