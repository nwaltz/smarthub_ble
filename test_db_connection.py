#!/usr/bin/env python3
"""
Test MongoDB Connection - Debug Script

Run this to see what the actual database connection error is.
"""
import glob
import os
from pymongo.mongo_client import MongoClient

# Get base path
base_path = os.path.dirname(os.path.abspath(__file__))

# Find PEM files
pem_files = glob.glob(base_path + '/*.pem')

print(f"Base path: {base_path}")
print(f"Looking for PEM files in: {base_path}")
print(f"Found {len(pem_files)} PEM file(s): {pem_files}")
print()

if not pem_files:
    print("❌ No PEM files found!")
    print(f"Please ensure your PEM certificate is in: {base_path}")
    exit(1)

for pem_file in pem_files:
    print(f"=" * 70)
    print(f"Testing connection with: {os.path.basename(pem_file)}")
    print(f"=" * 70)
    
    try:
        uri = "mongodb+srv://smarthub.gbdlpxs.mongodb.net/?authSource=$external&authMechanism=MONGODB-X509"
        
        print(f"📡 Creating MongoDB client...")
        client = MongoClient(
            uri,
            tls=True,
            tlsCertificateKeyFile=pem_file,
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
            socketTimeoutMS=10000
        )
        
        print(f"📡 Testing connection with ping...")
        result = client.admin.command('ping')
        
        print(f"✅ SUCCESS!")
        print(f"   Ping result: {result}")
        print(f"   Database names: {client.list_database_names()[:5]}")  # First 5
        
        # Test accessing Smarthub database
        print(f"📊 Testing Smarthub database access...")
        db = client.Smarthub
        print(f"   Collections: {db.list_collection_names()}")
        
        client.close()
        print(f"✅ All tests passed with {os.path.basename(pem_file)}")
        print()
        break
        
    except Exception as e:
        print(f"❌ FAILED with {os.path.basename(pem_file)}")
        print(f"   Error type: {type(e).__name__}")
        print(f"   Error message: {e}")
        print()
        
        import traceback
        print("Full traceback:")
        traceback.print_exc()
        print()
        continue

print("=" * 70)
print("Test complete.")
