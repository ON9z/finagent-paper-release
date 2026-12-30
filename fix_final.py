import sqlite3
from src.utils.config_loader import get_data_dir


def main():

    db_path = str(get_data_dir() / "database" / "agent_memory.db")
    conn = sqlite3.connect(db_path)
    # Keep only 1 consolidation per type
    for pattern in ['%缩量%', '%本周%']:
        cur = conn.execute(
            "SELECT MAX(id) FROM agent_memories WHERE date='2026-07-31' AND category='lesson_learned' AND content LIKE ?",
            (pattern,))
        keep = cur.fetchone()[0]
        if keep:
            cur = conn.execute(
                "DELETE FROM agent_memories WHERE date='2026-07-31' AND category='lesson_learned' AND content LIKE ? AND id != ?",
                (pattern, keep))
            print(f"Pattern '{pattern}': deleted {cur.rowcount}, kept id={keep}")
    conn.commit()
    conn.close()
    print("Done")


if __name__ == "__main__":
    main()
