import sqlalchemy
from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg2://postgres:123456789@localhost:5432/db_cadinen')
with engine.connect() as conn:
    conn.execute(text("ALTER TABLE studies DROP CONSTRAINT IF EXISTS studies_predicted_class_check"))
    conn.execute(text("ALTER TABLE studies DROP CONSTRAINT IF EXISTS studies_status_check"))
    conn.commit()
    print("Constraints dropped successfully.")
