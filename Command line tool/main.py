#!/usr/bin/env python3

import os
import re
import subprocess
import sys

BANNER = r"""
        .__            __                                        .__            __    ________                                __                 
__  _  _|  |__ _____ _/  |_  ___________  ______ ______     ____ |  |__ _____ _/  |_  \______ \   ____   ___________ ___.__._/  |_  ___________  
\ \/ \/ /  |  \\__  \\   __\/  ___/\__  \ \____ \\____ \  _/ ___\|  |  \\__  \\   __\  |    |  \_/ __ \_/ ___\_  __ <   |  |\   __\/ __ \_  __ \ 
 \     /|   Y  \/ __ \|  |  \___ \  / __ \|  |_> >  |_> > \  \___|   Y  \/ __ \|  |    |    `   \  ___/\  \___|  | \/\___  | |  | \  ___/|  | \/ 
  \/\_/ |___|  (____  /__| /____  >(____  /   __/|   __/   \___  >___|  (____  /__|   /_______  /\___  >\___  >__|   / ____| |__|  \___  >__|    
             \/     \/          \/      \/|__|   |__|          \/     \/     \/               \/     \/     \/       \/                \/        
"""

def run_command(command, print_output=True):
    """Run shell command and return status."""
    try:
        result = subprocess.run(command, shell=True, capture_output=not print_output, text=True)
        return result.returncode == 0
    except Exception as e:
        print(f"Error running command: {e}")
        return False

def validate_key(key):
    key = re.sub(r"[^0-9a-fA-F]", "", key)
    if len(key) != 64:
        return None
    return key

def verify_sqlite(db_file):
    if not os.path.exists(db_file):
        return False
    try:
        with open(db_file, "rb") as f:
            header = f.read(16)
        return header.startswith(b"SQLite")
    except:
        return False

def decrypt_chat():
    print("\n[Option 1: Decrypt Chat with key]")
    crypt_path = input("enter Path of Encrptef mgstore.crypt14 0r 15 : ").strip()
    # Clean quotes if user dragged and dropped the file
    crypt_path = crypt_path.strip('\'"')
    
    if not crypt_path or not os.path.exists(crypt_path):
        print(f"❌ Error: Crypt file '{crypt_path}' not found.")
        return

    raw_key = input("enter Key(64) : ").strip()
    key = validate_key(raw_key)
    if not key:
        print("❌ Error: Invalid encryption key. Expected 64 hex characters.")
        return

    print("\n🔑 Creating key file...")
    # Delete existing key file if it exists to allow wacreatekey to run
    key_file = "encrypted_backup.key"
    if os.path.exists(key_file):
        try:
            os.remove(key_file)
        except Exception as e:
            print(f"⚠️ Warning: Could not remove existing {key_file}: {e}")

    if not run_command(f'wacreatekey --hex "{key}"'):
        print("❌ Failed to create encrypted_backup.key file.")
        return

    print("🔓 Decrypting database...")
    output_db = "msgstore.db"
    
    # Remove old database if exists to avoid conflict
    if os.path.exists(output_db):
        try:
            os.remove(output_db)
        except Exception as e:
            print(f"⚠️ Warning: Could not remove existing msgstore.db: {e}")

    cmd = f'wadecrypt encrypted_backup.key "{crypt_path}" "{output_db}"'
    if not run_command(cmd):
        print("❌ Decryption failed. Please check the encryption key and crypt file.")
        return

    if verify_sqlite(output_db):
        size_mb = os.path.getsize(output_db) / (1024 * 1024)
        print("✅ Database successfully decrypted and verified.")
        print(f"📄 Decrypted File: {output_db} ({size_mb:.2f} MB)")
        print("\nYour Chat is Decrpted , Use Whatsapp Viewer to analyis the Decrpted Chat")
    else:
        print("❌ Decrypted output is not a valid SQLite database.")

def extract_key():
    print("\n[Option 2: Extract key from phone]")
    print("-----------------------------------------------------------------")
    print(" USB Connection Instructions:")
    print(" 1. Connect your Android phone to this computer via USB cable.")
    print(" 2. Open phone Settings -> About Phone -> Tap 'Build Number' 7 times.")
    print(" 3. Go to Settings -> Developer Options -> Enable 'USB Debugging'.")
    print(" 4. Unlock your phone screen and allow authorization if prompted.")
    print("-----------------------------------------------------------------")
    input("Press Enter once your USB connection is ready and phone is connected...")

    print("\n⚡ Installing/updating 'wakdbe' tool via pip...")
    # Run pip install wakdbe using current python interpreter to avoid global path resolution issues
    pip_cmd = f'"{sys.executable}" -m pip install wakdbe'
    if not run_command(pip_cmd):
        print("⚠️ Warning: Failed to install 'wakdbe' automatically. Please run 'pip install wakdbe' manually.")
    
    print("\n⚡ Running wakdbe key extraction script...")
    # Attempt running directly, fall back to running via python module if needed
    success = run_command("wakdbe")
    if not success:
        print("🔄 Retrying wakdbe using python module launcher...")
        success = run_command(f'"{sys.executable}" -m wakdbe')
    
    if success:
        print("\n✅ Key extraction completed successfully!")
    else:
        print("\n❌ Failed to run wakdbe. Please check your USB debugging settings and adb device connection.")

def main():
    while True:
        print(BANNER)
        print("             o ASCII Art written whatsapp chat decrpter \n")
        print("  1.Decrted Chat with key")
        print("  2 Extract key from phone")
        print("  3. Exit\n")
        
        choice = input("input : ").strip()
        if choice == '1':
            decrypt_chat()
        elif choice == '2':
            extract_key()
        elif choice == '3':
            print("Goodbye!")
            break
        else:
            print("❌ Invalid option. Please select 1, 2, or 3.")
        
        print("\n" + "="*50 + "\n")

if __name__ == "__main__":
    main()