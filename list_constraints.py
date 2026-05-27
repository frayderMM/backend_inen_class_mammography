import sqlalchemy
from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg2://postgres:123456789@localhost:5432/db_cadinen')
with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT conname, pg_get_constraintdef(oid) 
        FROM pg_constraint 
        WHERE conrelid = 'studies'::regclass;
    """))
    for row in result:
        print(f"Constraint: {row[0]} -> {row[1]}")
