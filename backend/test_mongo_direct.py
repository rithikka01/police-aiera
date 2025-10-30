import certifi
from pymongo import MongoClient

URI = "mongodb+srv://police_user:Rithi12345@cluster0.gvc15fk.mongodb.net/police_aiera?retryWrites=true&w=majority"

client = MongoClient(URI, tls=True, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=20000)
print(client.admin.command("ping"))   # expect {'ok': 1.0}
print("✅ Connected")
