"""Normalize minute_bars timestamps — handle duplicates cleanly."""
import sqlite3


def main():

    conn = sqlite3.connect("<EXCLUDED_DATA_ROOT>/minute_bars.db")

    # 1. Check formats
    print("Before:")
    for row in conn.execute(
        "SELECT length(timestamp), COUNT(*) FROM minute_bars GROUP BY 1 ORDER BY 1"
    ).fetchall():
        print(f"  len={row[0]}: {row[1]:,} bars")

    # 2. Delete short-format bars where a long-format duplicate already exists
    cur = conn.execute("""
    DELETE FROM minute_bars WHERE length(timestamp)=16
    AND (code, timestamp || ':00') IN (
        SELECT code, timestamp FROM minute_bars WHERE length(timestamp)=19
    )
""")
    deleted_dup = cur.rowcount
    print(f"\nDeleted duplicates (HH:MM already has HH:MM:SS counterpart): {deleted_dup}")

    # 3. Now safe to normalize remaining short-format bars
    cur = conn.execute(
        "UPDATE minute_bars SET timestamp = timestamp || ':00' WHERE length(timestamp) = 16"
    )
    updated = cur.rowcount
    print(f"Normalized HH:MM → HH:MM:SS: {updated}")

    conn.commit()

    # 4. Verify
    print("\nAfter:")
    for row in conn.execute(
        "SELECT length(timestamp), COUNT(*) FROM minute_bars GROUP BY 1 ORDER BY 1"
    ).fetchall():
        print(f"  len={row[0]}: {row[1]:,} bars")

    total = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
    print(f"\nTotal bars: {total:,}")
    print(f"Net change: {deleted_dup + updated} operations ({deleted_dup} duplicates removed)")

    conn.close()
    print("Done")


if __name__ == "__main__":
    main()
