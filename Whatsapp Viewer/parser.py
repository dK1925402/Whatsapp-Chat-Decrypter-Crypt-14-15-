import os
import sqlite3
import base64
import glob
import vobject
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MSGSTORE_DB = os.path.join(BASE_DIR, "msgstore.db")
ARCHIVE_DB = os.path.join(BASE_DIR, "archive.db")
VCARDS_DIR = os.path.join(BASE_DIR, "WhatsApp", "vCards")
THUMBNAILS_DIR = os.path.join(BASE_DIR, "WhatsApp", "thumbnails")

def clean_jid(jid):
    if not jid:
        return ""
    if "@" in jid:
        local, domain = jid.split("@", 1)
        if "." in local:
            local = local.split(".", 1)[0]
        return f"{local}@{domain}"
    else:
        if "." in jid:
            jid = jid.split(".", 1)[0]
        return jid

def detect_version(conn):
    """Detect msgstore.db structure version."""
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = {row[0] for row in cursor.fetchall()}
    
    if "jid" in tables and "chat" in tables and "message" in tables:
        # Check columns of message
        cursor.execute("PRAGMA table_info(message)")
        cols = {row[1] for row in cursor.fetchall()}
        if "text_data" in cols:
            return "v12_or_newer"
    return "legacy"

def normalize_phone(phone_str):
    """Normalize a phone number to digits only, e.g., 919818654561."""
    if not phone_str:
        return ""
    clean = "".join(c for c in phone_str if c.isdigit())
    if clean.startswith("00"):
        clean = clean[2:]
    return clean

def parse_vcf_files():
    """Parse all vCards in VCARDS_DIR and return a dict of jid -> contact_info."""
    contacts = {}
    vcf_pattern = os.path.join(VCARDS_DIR, "*.vcf")
    vcf_files = glob.glob(vcf_pattern)
    
    print(f"Parsing {len(vcf_files)} VCF files...")
    for path in vcf_files:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                card_data = f.read()
                
            for card in vobject.readComponents(card_data):
                fn = getattr(card, "fn", None)
                display_name = fn.value if fn else os.path.splitext(os.path.basename(path))[0]
                
                tel_list = getattr(card, "tel_list", [])
                phone = ""
                jid = ""
                for tel in tel_list:
                    raw_phone = tel.value
                    waid = ""
                    if hasattr(tel, "params"):
                        for param_name, param_vals in tel.params.items():
                            if param_name.lower() == "waid":
                                waid = param_vals[0]
                                break
                    
                    phone_clean = normalize_phone(raw_phone)
                    if waid:
                        jid = f"{waid}@s.whatsapp.net"
                        phone = raw_phone
                        break
                    elif phone_clean:
                        jid = f"{phone_clean}@s.whatsapp.net"
                        phone = raw_phone
                
                email_list = getattr(card, "email_list", [])
                email = email_list[0].value if email_list else ""
                
                org = getattr(card, "org", None)
                org_str = org.value[0] if org and org.value else ""
                
                note = getattr(card, "note", None)
                note_str = note.value if note else ""
                
                if jid:
                    contacts[jid] = {
                        "jid": jid,
                        "phone": phone,
                        "display_name": display_name,
                        "email": email,
                        "organization": org_str,
                        "notes": note_str
                    }
        except Exception as e:
            print(f"Error parsing VCF {path}: {e}")
            
    return contacts

def parse_db_vcards(conn, contacts):
    """Enrich contacts dict with vCards stored in message_vcard table."""
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='message_vcard'")
    if not cursor.fetchone():
        return
        
    cursor.execute("SELECT vcard FROM message_vcard WHERE vcard IS NOT NULL")
    rows = cursor.fetchall()
    print(f"Parsing {len(rows)} vCards from database...")
    for (vcard_text,) in rows:
        try:
            for card in vobject.readComponents(vcard_text):
                fn = getattr(card, "fn", None)
                display_name = fn.value if fn else "Shared Contact"
                
                tel_list = getattr(card, "tel_list", [])
                phone = ""
                jid = ""
                for tel in tel_list:
                    raw_phone = tel.value
                    waid = ""
                    if hasattr(tel, "params"):
                        for param_name, param_vals in tel.params.items():
                            if param_name.lower() == "waid":
                                waid = param_vals[0]
                                break
                    phone_clean = normalize_phone(raw_phone)
                    if waid:
                        jid = f"{waid}@s.whatsapp.net"
                        phone = raw_phone
                        break
                    elif phone_clean:
                        jid = f"{phone_clean}@s.whatsapp.net"
                        phone = raw_phone
                        
                email_list = getattr(card, "email_list", [])
                email = email_list[0].value if email_list else ""
                org = getattr(card, "org", None)
                org_str = org.value[0] if org and org.value else ""
                note = getattr(card, "note", None)
                note_str = note.value if note else ""
                
                if jid and jid not in contacts:
                    contacts[jid] = {
                        "jid": jid,
                        "phone": phone,
                        "display_name": display_name,
                        "email": email,
                        "organization": org_str,
                        "notes": note_str
                    }
        except Exception:
            pass

def main():
    start_time = time.time()
    print("=== WHATSAPP ARCHIVE BUILDER ===")
    
    if not os.path.exists(MSGSTORE_DB):
        print(f"Error: {MSGSTORE_DB} not found! Run decryption first.")
        return
        
    contacts = parse_vcf_files()
    
    msg_conn = sqlite3.connect(MSGSTORE_DB)
    db_version = detect_version(msg_conn)
    print(f"Detected WhatsApp database version: {db_version}")
    
    parse_db_vcards(msg_conn, contacts)
    print(f"Total contacts parsed: {len(contacts)}")
    
    if os.path.exists(ARCHIVE_DB):
        try:
            os.remove(ARCHIVE_DB)
            print(f"Removed old {ARCHIVE_DB}")
        except Exception as e:
            print(f"Warning: Could not remove {ARCHIVE_DB} ({e}). Cleaning existing database tables instead.")
            try:
                clean_conn = sqlite3.connect(ARCHIVE_DB)
                clean_cursor = clean_conn.cursor()
                clean_cursor.execute("PRAGMA foreign_keys = OFF")
                clean_cursor.execute("DROP TABLE IF EXISTS messages_fts")
                for table in ["metadata", "contacts", "chats", "messages", "reactions", "calls", "group_participants", "message_thumbnails", "media_thumbnails"]:
                    clean_cursor.execute(f"DROP TABLE IF EXISTS {table}")
                clean_conn.commit()
                clean_conn.close()
                print("Database cleared successfully.")
            except Exception as ex:
                print(f"Error cleaning existing database tables: {ex}")
        
    arc_conn = sqlite3.connect(ARCHIVE_DB)
    arc_cursor = arc_conn.cursor()
    
    arc_cursor.execute("PRAGMA journal_mode = OFF")
    arc_cursor.execute("PRAGMA synchronous = OFF")
    arc_cursor.execute("PRAGMA cache_size = -20000")
    
    # Create tables
    arc_cursor.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        jid TEXT PRIMARY KEY,
        phone TEXT,
        display_name TEXT,
        email TEXT,
        organization TEXT,
        notes TEXT,
        avatar_path TEXT
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS chats (
        id INTEGER PRIMARY KEY,
        jid TEXT UNIQUE,
        name TEXT,
        chat_type TEXT,
        last_message_time INTEGER,
        last_message_text TEXT,
        unread_count INTEGER,
        archived INTEGER
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY,
        chat_id INTEGER,
        sender_jid TEXT,
        from_me INTEGER,
        timestamp INTEGER,
        message_type TEXT,
        text_data TEXT,
        media_path TEXT,
        media_size INTEGER,
        media_name TEXT,
        mime_type TEXT,
        latitude REAL,
        longitude REAL,
        place_name TEXT,
        place_address TEXT,
        reply_to_message_id INTEGER,
        is_forwarded INTEGER,
        is_deleted INTEGER,
        FOREIGN KEY (chat_id) REFERENCES chats (id),
        FOREIGN KEY (reply_to_message_id) REFERENCES messages (id)
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS reactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER,
        sender_jid TEXT,
        reaction TEXT,
        timestamp INTEGER,
        FOREIGN KEY (message_id) REFERENCES messages (id)
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS calls (
        id INTEGER PRIMARY KEY,
        jid TEXT,
        from_me INTEGER,
        timestamp INTEGER,
        video_call INTEGER,
        duration INTEGER,
        call_result INTEGER,
        bytes_transferred INTEGER,
        group_jid TEXT
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS group_participants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        user_jid TEXT,
        role TEXT,
        FOREIGN KEY (chat_id) REFERENCES chats (id)
    )""")
    
    # Tables for thumbnails in archive.db to make it self-contained
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS message_thumbnails (
        message_id INTEGER PRIMARY KEY,
        thumbnail BLOB
    )""")
    
    arc_cursor.execute("""
    CREATE TABLE IF NOT EXISTS media_thumbnails (
        media_hash TEXT PRIMARY KEY,
        thumbnail BLOB
    )""")
    
    # Save metadata
    arc_cursor.execute("INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)", ("version", db_version))
    arc_cursor.execute("INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)", ("import_time", str(int(time.time()))))
    
    # Insert contacts
    contact_rows = [
        (c["jid"], c["phone"], c["display_name"], c["email"], c["organization"], c["notes"], "")
        for c in contacts.values()
    ]
    arc_cursor.executemany(
        "INSERT INTO contacts (jid, phone, display_name, email, organization, notes, avatar_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
        contact_rows
    )
    print(f"Saved {len(contact_rows)} contacts to archive.")
    
    # Fetch fallback group subjects from message_system_with_group_nodes table if it exists
    fallback_subjects = {}
    msg_cursor = msg_conn.cursor()
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='message_system_with_group_nodes'")
    if msg_cursor.fetchone():
        try:
            msg_cursor.execute("""
                SELECT DISTINCT j.raw_string, n.group_subject
                FROM message_system_with_group_nodes n
                JOIN jid j ON n.group_jid_row_id = j._id
                WHERE n.group_subject IS NOT NULL AND n.group_subject != ''
            """)
            for jid, sub in msg_cursor.fetchall():
                if jid and sub:
                    fallback_subjects[jid] = sub
            print(f"Loaded {len(fallback_subjects)} fallback group subjects.")
        except Exception as e:
            print(f"Error loading fallback subjects: {e}")

    # Fetch chats from msgstore
    msg_cursor.execute("""
        SELECT c._id, j.raw_string, c.subject, c.unseen_message_count, c.archived, c.sort_timestamp
        FROM chat c
        JOIN jid j ON c.jid_row_id = j._id
    """)
    chat_rows = msg_cursor.fetchall()
    
    chat_inserts = []
    jid_to_chat_id = {}
    for cid, jid, subject, unseen, archived, sort_ts in chat_rows:
        if not jid:
            continue
            
        cleaned_jid = clean_jid(jid)
        
        if cleaned_jid.endswith("@g.us"):
            name = subject if subject else fallback_subjects.get(cleaned_jid, fallback_subjects.get(jid, f"Group {cleaned_jid.split('@')[0]}"))
            chat_type = "group"
        elif cleaned_jid.endswith("@broadcast"):
            name = subject if subject else f"Broadcast List"
            chat_type = "broadcast"
        else:
            chat_type = "direct"
            if cleaned_jid in contacts:
                name = contacts[cleaned_jid]["display_name"]
            else:
                name = "+" + cleaned_jid.split("@")[0]
                
        chat_inserts.append((cid, cleaned_jid, name, chat_type, sort_ts, "", unseen, archived))
        jid_to_chat_id[cleaned_jid] = cid
        
    arc_cursor.executemany(
        "INSERT OR IGNORE INTO chats (id, jid, name, chat_type, last_message_time, last_message_text, unread_count, archived) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        chat_inserts
    )
    print(f"Saved {len(chat_inserts)} chats to archive.")
    
    # Index message keys
    print("Indexing message keys for replies...")
    msg_cursor.execute("SELECT _id, key_id FROM message WHERE key_id IS NOT NULL")
    key_to_id = {row[1]: row[0] for row in msg_cursor.fetchall()}
    print(f"Loaded {len(key_to_id)} message keys.")
    
    # Fetch reply links
    print("Loading reply references...")
    msg_cursor.execute("SELECT message_row_id, key_id FROM message_quoted WHERE key_id IS NOT NULL")
    replies_map = {}
    for msg_row_id, quoted_key in msg_cursor.fetchall():
        if quoted_key in key_to_id:
            replies_map[msg_row_id] = key_to_id[quoted_key]
            
    # Load messages
    print("Importing messages...")
    msg_cursor.execute("""
        SELECT m._id, m.chat_row_id, m.from_me, m.timestamp, m.message_type, m.text_data, m.origination_flags,
               mm.file_path, mm.file_size, mm.media_name, mm.mime_type,
               ml.latitude, ml.longitude, ml.place_name, ml.place_address,
               j.raw_string as sender_jid
        FROM message m
        LEFT JOIN message_media mm ON m._id = mm.message_row_id
        LEFT JOIN message_location ml ON m._id = ml.message_row_id
        LEFT JOIN jid j ON m.sender_jid_row_id = j._id
    """)
    
    message_inserts = []
    count = 0
    
    while True:
        batch = msg_cursor.fetchmany(10000)
        if not batch:
            break
            
        for row in batch:
            mid, chat_id, from_me, timestamp, mtype_int, text_data, orig_flags, \
            file_path, file_size, media_name, mime_type, \
            latitude, longitude, place_name, place_address, sender_jid = row
            
            sender_jid = clean_jid(sender_jid) if sender_jid else None
            
            mtype = "other"
            if mtype_int == 0:
                mtype = "text"
            elif mtype_int == 1:
                mtype = "image"
            elif mtype_int == 2:
                mtype = "audio"
            elif mtype_int == 3:
                mtype = "video"
            elif mtype_int == 4:
                mtype = "contact"
            elif mtype_int == 5:
                mtype = "location"
            elif mtype_int == 9:
                mtype = "document"
            elif mtype_int == 20:
                mtype = "sticker"
            elif mtype_int == 66:
                mtype = "poll"
            elif mtype_int in (15, 16):
                mtype = "deleted"
                
            if from_me == 1:
                sender = "me"
            else:
                sender = sender_jid if sender_jid else ""
                
            reply_to = replies_map.get(mid, None)
            is_forwarded = 1 if (orig_flags and (orig_flags & 7) != 0) else 0
            is_deleted = 1 if mtype_int in (15, 16) else 0
            
            if mtype == "deleted":
                text_data = "🚫 This message was deleted"
                
            message_inserts.append((
                mid, chat_id, sender, from_me, timestamp, mtype, text_data,
                file_path, file_size, media_name, mime_type,
                latitude, longitude, place_name, place_address,
                reply_to, is_forwarded, is_deleted
            ))
            
        count += len(batch)
        print(f"Parsed {count} messages...")
        
    print(f"Writing {len(message_inserts)} messages to archive.db...")
    arc_cursor.executemany("""
        INSERT OR IGNORE INTO messages (
            id, chat_id, sender_jid, from_me, timestamp, message_type, text_data,
            media_path, media_size, media_name, mime_type,
            latitude, longitude, place_name, place_address,
            reply_to_message_id, is_forwarded, is_deleted
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, message_inserts)
    
    # Load message reactions
    print("Importing reactions...")
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='message_add_on_reaction'")
    if msg_cursor.fetchone():
        msg_cursor.execute("""
            SELECT a.parent_message_row_id, j.raw_string, r.reaction, r.sender_timestamp
            FROM message_add_on a
            JOIN message_add_on_reaction r ON a._id = r.message_add_on_row_id
            LEFT JOIN jid j ON a.sender_jid_row_id = j._id
        """)
        reaction_rows = msg_cursor.fetchall()
        reaction_inserts = []
        for parent_id, sender_jid, reaction, ts in reaction_rows:
            if not sender_jid:
                sender_jid = "me"
            else:
                sender_jid = clean_jid(sender_jid)
            reaction_inserts.append((parent_id, sender_jid, reaction, ts))
            
        arc_cursor.executemany(
            "INSERT INTO reactions (message_id, sender_jid, reaction, timestamp) VALUES (?, ?, ?, ?)",
            reaction_inserts
        )
        print(f"Saved {len(reaction_inserts)} reactions to archive.")
        
    # Load calls
    print("Importing calls...")
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='call_log'")
    if msg_cursor.fetchone():
        msg_cursor.execute("""
            SELECT cl._id, j.raw_string, cl.from_me, cl.timestamp, cl.video_call, cl.duration, cl.call_result, cl.bytes_transferred, j_g.raw_string
            FROM call_log cl
            LEFT JOIN jid j ON cl.jid_row_id = j._id
            LEFT JOIN jid j_g ON cl.group_jid_row_id = j_g._id
        """)
        call_rows = msg_cursor.fetchall()
        call_inserts = []
        for cid, contact_jid, from_me, ts, video, duration, result, bytes_tx, group_jid in call_rows:
            cleaned_contact_jid = clean_jid(contact_jid) if contact_jid else None
            cleaned_group_jid = clean_jid(group_jid) if group_jid else None
            call_inserts.append((cid, cleaned_contact_jid, from_me, ts, video, duration, result, bytes_tx, cleaned_group_jid))
            
        arc_cursor.executemany("""
            INSERT OR IGNORE INTO calls (
                id, jid, from_me, timestamp, video_call, duration, call_result, bytes_transferred, group_jid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, call_inserts)
        print(f"Saved {len(call_inserts)} call records.")
        
    # Load group participants
    print("Importing group participants...")
    group_parts = []
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='group_participants'")
    if msg_cursor.fetchone():
        msg_cursor.execute("SELECT gjid, jid, admin FROM group_participants")
        for gjid, jid, admin in msg_cursor.fetchall():
            cleaned_gjid = clean_jid(gjid)
            cleaned_jid = clean_jid(jid)
            chat_id = jid_to_chat_id.get(cleaned_gjid, None)
            if chat_id and cleaned_jid:
                role = "admin" if admin == 1 else "member"
                group_parts.append((chat_id, cleaned_jid, role))
                
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='group_participant_user'")
    if msg_cursor.fetchone():
        msg_cursor.execute("""
            SELECT j_g.raw_string, j_u.raw_string, gpu.rank
            FROM group_participant_user gpu
            JOIN jid j_g ON gpu.group_jid_row_id = j_g._id
            JOIN jid j_u ON gpu.user_jid_row_id = j_u._id
        """)
        for gjid, jid, rank in msg_cursor.fetchall():
            cleaned_gjid = clean_jid(gjid)
            cleaned_jid = clean_jid(jid)
            chat_id = jid_to_chat_id.get(cleaned_gjid, None)
            if chat_id and cleaned_jid:
                role = "admin" if (rank and rank > 0) else "member"
                group_parts.append((chat_id, cleaned_jid, role))
                
    unique_parts = list(set(group_parts))
    arc_cursor.executemany(
        "INSERT INTO group_participants (chat_id, user_jid, role) VALUES (?, ?, ?)",
        unique_parts
    )
    print(f"Saved {len(unique_parts)} group participants.")
    
    # Load thumbnails
    print("Importing message thumbnails...")
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='message_thumbnail'")
    if msg_cursor.fetchone():
        msg_cursor.execute("SELECT message_row_id, thumbnail FROM message_thumbnail WHERE thumbnail IS NOT NULL")
        thumb_rows = msg_cursor.fetchall()
        arc_cursor.executemany(
            "INSERT OR REPLACE INTO message_thumbnails (message_id, thumbnail) VALUES (?, ?)",
            thumb_rows
        )
        print(f"Saved {len(thumb_rows)} message thumbnails.")
        
    print("Importing media hash thumbnails...")
    msg_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='media_hash_thumbnail'")
    if msg_cursor.fetchone():
        msg_cursor.execute("SELECT media_hash, thumbnail FROM media_hash_thumbnail WHERE thumbnail IS NOT NULL")
        media_thumb_rows = msg_cursor.fetchall()
        arc_cursor.executemany(
            "INSERT OR REPLACE INTO media_thumbnails (media_hash, thumbnail) VALUES (?, ?)",
            media_thumb_rows
        )
        print(f"Saved {len(media_thumb_rows)} media hash thumbnails.")
        
    # Update last_message details in chats table
    print("Updating chat previews...")
    arc_cursor.execute("""
        SELECT chat_id, text_data, timestamp 
        FROM messages 
        WHERE id IN (SELECT MAX(id) FROM messages GROUP BY chat_id)
    """)
    last_msgs = arc_cursor.fetchall()
    chat_updates = []
    for chat_id, text, ts in last_msgs:
        snippet = text[:100] if text else "Media attachment"
        chat_updates.append((ts, snippet, chat_id))
        
    arc_cursor.executemany(
        "UPDATE chats SET last_message_time = ?, last_message_text = ? WHERE id = ?",
        chat_updates
    )
    
    # Create indexes
    print("Creating indexes...")
    arc_cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat_id ON messages (chat_id)")
    arc_cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages (timestamp)")
    arc_cursor.execute("CREATE INDEX IF NOT EXISTS idx_calls_timestamp ON calls (timestamp)")
    arc_cursor.execute("CREATE INDEX IF NOT EXISTS idx_reactions_message_id ON reactions (message_id)")
    
    # Create FTS5 search table
    print("Building SQLite FTS5 search index...")
    arc_cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
            message_id UNINDEXED,
            text_data,
            media_name,
            content='messages',
            content_rowid='id'
        )
    """)
    
    # Populate FTS5 table
    arc_cursor.execute("""
        INSERT INTO messages_fts (rowid, message_id, text_data, media_name)
        SELECT id, id, text_data, media_name FROM messages
    """)
    
    arc_conn.commit()
    print("Archive database compilation completed successfully!")
    print(f"Total processing time: {time.time() - start_time:.2f} seconds.")
    
    msg_conn.close()
    arc_conn.close()

if __name__ == '__main__':
    main()
