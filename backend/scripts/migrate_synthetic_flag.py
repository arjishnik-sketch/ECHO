import sys
from pathlib import Path

root_dir = Path(r"D:\AI\Projects\ECHO")
backend_dir = root_dir / "backend"
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(backend_dir))

from backend.app.db.session import engine
from sqlalchemy import text

def migrate():
    with engine.connect() as conn:
        print("Adding is_synthetic column to instruments if not exists...")
        conn.execute(text("ALTER TABLE instruments ADD COLUMN IF NOT EXISTS is_synthetic BOOLEAN NOT NULL DEFAULT FALSE;"))
        conn.execute(text("UPDATE instruments SET is_synthetic = TRUE WHERE symbol = 'TESTSTREAM' OR symbol LIKE 'TEST%';"))
        conn.commit()

        row = conn.execute(text("SELECT id, symbol, exchange_code, is_active, is_synthetic FROM instruments WHERE symbol = 'TESTSTREAM';")).fetchone()
        print("TESTSTREAM state:", dict(row._mapping) if row else "None")

        distribution = conn.execute(text("SELECT is_synthetic, COUNT(*) FROM instruments GROUP BY is_synthetic;")).fetchall()
        print("Synthetic distribution:", [dict(r._mapping) for r in distribution])

if __name__ == "__main__":
    migrate()
