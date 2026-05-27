import sqlalchemy
from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg2://postgres:123456789@localhost:5432/db_cadinen')
with engine.connect() as conn:
    # Prediction table
    conn.execute(text("ALTER TABLE predictions ADD COLUMN IF NOT EXISTS laterality VARCHAR(20)"))
    conn.execute(text("ALTER TABLE predictions ADD COLUMN IF NOT EXISTS mask_path_mlo TEXT"))
    conn.execute(text("ALTER TABLE predictions ADD COLUMN IF NOT EXISTS mask_path_cc TEXT"))
    conn.execute(text("ALTER TABLE predictions ADD COLUMN IF NOT EXISTS processed_image_mlo TEXT"))
    conn.execute(text("ALTER TABLE predictions ADD COLUMN IF NOT EXISTS processed_image_cc TEXT"))
    
    # Detection table
    conn.execute(text("ALTER TABLE detections ADD COLUMN IF NOT EXISTS view_type VARCHAR(10)"))
    
    conn.commit()
    print("Columns added successfully.")
