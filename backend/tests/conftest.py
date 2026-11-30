import os

os.environ["DATABASE_URL"] = "sqlite:///./test_freshscan.db"
os.environ["UPLOAD_DIR"] = "test_uploads"