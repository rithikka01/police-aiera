from pymongo import MongoClient
import os
from dotenv import load_dotenv

# Load your .env file
load_dotenv()

# Get the Mongo URI from .env
MONGO_URI = os.getenv("MONGO_URI")

# Try connecting to MongoDB
try:
    client = MongoClient(MONGO_URI)
    print("✅ Connected successfully!")
    print("Databases available:", client.list_database_names())
except Exception as e:
    print("❌ Connection failed:", e)
