import os
import sqlite3
import urllib.request
import re
from collections import Counter
from flask import Flask, render_template, jsonify, request, Response, send_file
import time
import threading
from parser import main as run_parser
from ai import analyze_chat
import json

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARCHIVE_DB = os.path.join(BASE_DIR, "archive.db")

compilation_status = {
    "is_compiling": False,
    "error": None
}

def is_db_ready():
    if compilation_status["is_compiling"]:
        return False
    if not os.path.exists(ARCHIVE_DB):
        return False
    conn = None
    try:
        conn = sqlite3.connect(ARCHIVE_DB)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='chats'")
        res = cursor.fetchone()
        return res is not None
    except:
        return False
    finally:
        if conn:
            conn.close()


# CDN Assets for offline cache
ASSETS = {
    "static/css/bootstrap.min.css": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
    "static/js/bootstrap.bundle.min.js": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
    "static/js/htmx.min.js": "https://unpkg.com/htmx.org@1.9.12/dist/htmx.min.js",
    "static/js/alpine.min.js": "https://unpkg.com/alpinejs@3.14.0/dist/cdn.min.js",
    "static/js/chart.umd.js": "https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.js"
}

def ensure_assets():
    """Download required CSS/JS libraries for offline use."""
    for path, url in ASSETS.items():
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            print(f"Downloading offline asset: {path}...")
            try:
                req = urllib.request.Request(
                    url, 
                    headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
                )
                with urllib.request.urlopen(req) as response:
                    with open(path, "wb") as f:
                        f.write(response.read())
                print(f"Successfully cached {path}")
            except Exception as e:
                print(f"Failed to cache {path}: {e}")

def get_db():
    conn = sqlite3.connect(ARCHIVE_DB)
    conn.row_factory = sqlite3.Row
    return conn

# Helper function to generate SVG initials avatar
def generate_avatar_svg(name):
    # Get initials
    parts = name.strip().split()
    if len(parts) >= 2:
        initials = parts[0][0] + parts[-1][0]
    elif len(parts) == 1 and len(parts[0]) > 0:
        initials = parts[0][:2]
    else:
        initials = "?"
    initials = initials.upper()
    
    # Generate background color based on name hash
    colors = ["#1abc9c", "#2ecc71", "#3498db", "#9b59b6", "#34495e", "#16a085", "#27ae60", "#2980b9", "#8e44ad", "#2c3e50", "#f1c40f", "#e67e22", "#e74c3c"]
    color_idx = abs(hash(name)) % len(colors)
    bg_color = colors[color_idx]
    
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="50" height="50" viewBox="0 0 50 50">
        <circle cx="25" cy="25" r="25" fill="{bg_color}" />
        <text x="50%" y="55%" dominant-baseline="middle" text-anchor="middle" font-size="20" font-family="Arial, sans-serif" font-weight="bold" fill="#ffffff">{initials}</text>
    </svg>"""
    return svg

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/db-status")
def get_db_status():
    ready = is_db_ready()
    return jsonify({
        "ready": ready,
        "is_compiling": compilation_status["is_compiling"],
        "error": compilation_status["error"]
    })

@app.route("/api/upload-db", methods=["POST"])
def upload_db():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400
        
    try:
        file.save(os.path.join(BASE_DIR, "msgstore.db"))
    except Exception as e:
        return jsonify({"error": f"Failed to save file: {e}"}), 500
        
    if os.path.exists(ARCHIVE_DB):
        try:
            os.remove(ARCHIVE_DB)
        except Exception as e:
            print(f"Error removing archive.db: {e}")
            
    compilation_status["is_compiling"] = True
    compilation_status["error"] = None
    
    def compile_db_thread():
        try:
            run_parser()
        except Exception as e:
            print(f"Compilation thread error: {e}")
            compilation_status["error"] = str(e)
        finally:
            compilation_status["is_compiling"] = False
            
    threading.Thread(target=compile_db_thread).start()
    return jsonify({"status": "processing"})

@app.route("/api/decrypt-db", methods=["POST"])
def decrypt_db():
    if "crypt_file" not in request.files:
        return jsonify({"error": "No crypt file uploaded"}), 400
    
    crypt_file = request.files["crypt_file"]
    if crypt_file.filename == "":
        return jsonify({"error": "Crypt file is empty"}), 400
        
    key_hex = request.form.get("key", "").strip()
    key_file = request.files.get("key_file", None)
    
    if not key_hex and (not key_file or key_file.filename == ""):
        return jsonify({"error": "Please provide an encryption key hex string or key file"}), 400

    # Save crypt file
    crypt_path = os.path.join(BASE_DIR, "msgstore.db.crypt15") # default temporary name
    if crypt_file.filename.endswith(".crypt14"):
        crypt_path = os.path.join(BASE_DIR, "msgstore.db.crypt14")
    elif crypt_file.filename.endswith(".crypt12"):
        crypt_path = os.path.join(BASE_DIR, "msgstore.db.crypt12")
        
    try:
        crypt_file.save(crypt_path)
    except Exception as e:
        return jsonify({"error": f"Failed to save crypt file: {e}"}), 500

    # Handle Key
    key_path = os.path.join(BASE_DIR, "encrypted_backup.key")
    try:
        if key_file and key_file.filename != "":
            key_file.save(key_path)
        else:
            # Clean hex key
            key_hex = re.sub(r"[^0-9a-fA-F]", "", key_hex)
            if len(key_hex) != 64:
                return jsonify({"error": "Invalid hex key. Expected 64 hexadecimal characters (256-bit)"}), 400
            
            # Execute wacreatekey to create key file
            import subprocess
            cmd = f'wacreatekey --hex "{key_hex}"'
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=BASE_DIR)
            if result.returncode != 0:
                return jsonify({"error": f"Failed to create key file: {result.stderr or result.stdout}"}), 500
    except Exception as e:
        return jsonify({"error": f"Error processing key: {e}"}), 500

    # Run Decryption
    try:
        import subprocess
        output_db = os.path.join(BASE_DIR, "msgstore.db")
        
        # Clean previous db if exists
        if os.path.exists(output_db):
            try:
                os.remove(output_db)
            except Exception as e:
                print(f"Error removing old msgstore.db: {e}")
                
        cmd = f'wadecrypt "{key_path}" "{crypt_path}" "{output_db}"'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=BASE_DIR)
        if result.returncode != 0:
            return jsonify({"error": f"Decryption failed: {result.stderr or result.stdout}"}), 500
            
        # Verify SQLite header
        if not os.path.exists(output_db):
            return jsonify({"error": "Decryption tool ran but msgstore.db was not created."}), 500
            
        with open(output_db, "rb") as f:
            header = f.read(16)
        if not header.startswith(b"SQLite"):
            return jsonify({"error": "Decrypted output file is not a valid SQLite database (header mismatch)."}), 500
            
        # Clean up temporary crypt file
        if os.path.exists(crypt_path):
            os.remove(crypt_path)
            
    except Exception as e:
        return jsonify({"error": f"Error running decryption: {e}"}), 500

    # If decryption succeeded, remove old archive.db and trigger compilation
    if os.path.exists(ARCHIVE_DB):
        try:
            os.remove(ARCHIVE_DB)
        except Exception as e:
            print(f"Error removing archive.db: {e}")
            
    compilation_status["is_compiling"] = True
    compilation_status["error"] = None
    
    def compile_db_thread():
        try:
            run_parser()
        except Exception as e:
            print(f"Compilation thread error: {e}")
            compilation_status["error"] = str(e)
        finally:
            compilation_status["is_compiling"] = False
            
    threading.Thread(target=compile_db_thread).start()
    return jsonify({"status": "processing"})

@app.route("/api/reset-db", methods=["POST"])
def reset_db():
    if os.path.exists(ARCHIVE_DB):
        try:
            os.remove(ARCHIVE_DB)
        except Exception as e:
            return jsonify({"error": f"Failed to reset database: {e}"}), 500
            
    compilation_status["is_compiling"] = False
    compilation_status["error"] = None
    return jsonify({"status": "reset"})


@app.route("/api/avatar/<jid>")
def get_avatar(jid):
    # Try to find contact name to generate avatar safely
    name = jid.split("@")[0]
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM chats WHERE jid = ?", (jid,))
        row = cursor.fetchone()
        if row and row["name"]:
            name = row["name"]
        conn.close()
    except Exception as e:
        # Database might not be initialized or uploaded yet, fallback to JID prefix
        pass
        
    svg_content = generate_avatar_svg(name)
    return Response(svg_content, mimetype="image/svg+xml")

@app.route("/api/chats")
def get_chats():
    search = request.args.get("search", "").strip()
    chat_type = request.args.get("type", "all").strip()
    
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        query = """
            SELECT id, jid, name, chat_type, last_message_time, last_message_text, unread_count, archived 
            FROM chats 
            WHERE 1=1
        """
        params = []
        
        if chat_type == "groups":
            query += " AND chat_type = 'group'"
        elif chat_type == "direct":
            query += " AND chat_type = 'direct'"
        elif chat_type == "broadcasts":
            query += " AND chat_type = 'broadcast'"
            
        if search:
            query += " AND name LIKE ?"
            params.append(f"%{search}%")
            
        query += " ORDER BY last_message_time DESC"
        
        cursor.execute(query, params)
        chats = [dict(row) for row in cursor.fetchall()]
        return jsonify(chats)
    finally:
        conn.close()

@app.route("/api/chat/<jid>")
def get_chat_detail(jid):
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, jid, name, chat_type, unread_count FROM chats WHERE jid = ?", (jid,))
        chat = cursor.fetchone()
        if not chat:
            return jsonify({"error": "Chat not found"}), 404
            
        chat_dict = dict(chat)
        
        # Get group participant counts or details
        if chat_dict["chat_type"] == "group":
            cursor.execute("""
                SELECT p.user_jid, p.role, c.display_name
                FROM group_participants p
                LEFT JOIN contacts c ON p.user_jid = c.jid
                WHERE p.chat_id = ?
            """, (chat_dict["id"],))
            participants = []
            for r in cursor.fetchall():
                p_name = r["display_name"] if r["display_name"] else "+" + r["user_jid"].split("@")[0]
                participants.append({
                    "jid": r["user_jid"],
                    "role": r["role"],
                    "name": p_name
                })
            chat_dict["participants"] = participants
            chat_dict["participant_count"] = len(participants)
        else:
            # Check if direct contact profile exists
            cursor.execute("SELECT * FROM contacts WHERE jid = ?", (jid,))
            contact = cursor.fetchone()
            chat_dict["contact_info"] = dict(contact) if contact else None
            
        return jsonify(chat_dict)
    finally:
        conn.close()

@app.route("/api/chat/<jid>/messages")
def get_messages(jid):
    limit = int(request.args.get("limit", 100))
    before_id = request.args.get("before_id", None)
    
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        # Get chat ID
        cursor.execute("SELECT id FROM chats WHERE jid = ?", (jid,))
        chat_row = cursor.fetchone()
        if not chat_row:
            return jsonify([])
        chat_id = chat_row["id"]
        
        query = """
            SELECT m.id, m.chat_id, m.sender_jid, m.from_me, m.timestamp, m.message_type, m.text_data,
                   m.media_path, m.media_size, m.media_name, m.mime_type,
                   m.latitude, m.longitude, m.place_name, m.place_address,
                   m.reply_to_message_id, m.is_forwarded, m.is_deleted,
                   c.display_name as sender_name,
                   parent.text_data as parent_text_data,
                   parent.sender_jid as parent_sender_jid,
                   parent_c.display_name as parent_sender_name
            FROM messages m
            LEFT JOIN contacts c ON m.sender_jid = c.jid
            LEFT JOIN messages parent ON m.reply_to_message_id = parent.id
            LEFT JOIN contacts parent_c ON parent.sender_jid = parent_c.jid
            WHERE m.chat_id = ?
              AND (m.message_type IN ('image', 'video', 'audio', 'document', 'sticker', 'location', 'poll') OR (m.text_data IS NOT NULL AND m.text_data != ''))
        """
        params = [chat_id]
        
        if before_id:
            query += " AND m.id < ?"
            params.append(before_id)
            
        query += " ORDER BY m.id DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        messages = [dict(row) for row in cursor.fetchall()]
        
        # Get reactions for these message IDs
        if messages:
            msg_ids = [m["id"] for m in messages]
            placeholder = ",".join("?" for _ in msg_ids)
            cursor.execute(f"""
                SELECT r.message_id, r.reaction, r.sender_jid, c.display_name as sender_name
                FROM reactions r
                LEFT JOIN contacts c ON r.sender_jid = c.jid
                WHERE r.message_id IN ({placeholder})
            """, msg_ids)
            reactions = {}
            for r in cursor.fetchall():
                mid = r["message_id"]
                if mid not in reactions:
                    reactions[mid] = []
                sender_name = r["sender_name"] if r["sender_name"] else ("Me" if r["sender_jid"] == "me" else "+" + r["sender_jid"].split("@")[0])
                reactions[mid].append({
                    "reaction": r["reaction"],
                    "sender_jid": r["sender_jid"],
                    "sender_name": sender_name
                })
                
            for m in messages:
                m["reactions"] = reactions.get(m["id"], [])
                
        # Sort chronological for display
        messages.reverse()
        return jsonify(messages)
    finally:
        conn.close()

@app.route("/api/media/thumbnail/message/<int:msg_id>")
def get_message_thumbnail(msg_id):
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT thumbnail FROM message_thumbnails WHERE message_id = ?", (msg_id,))
        row = cursor.fetchone()
        if row and row["thumbnail"]:
            return Response(row["thumbnail"], mimetype="image/jpeg")
        return jsonify({"error": "Thumbnail not found"}), 404
    finally:
        conn.close()

@app.route("/api/media/thumbnail/media_hash/<media_hash>")
def get_media_thumbnail(media_hash):
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT thumbnail FROM media_thumbnails WHERE media_hash = ?", (media_hash,))
        row = cursor.fetchone()
        if row and row["thumbnail"]:
            return Response(row["thumbnail"], mimetype="image/png")
        return jsonify({"error": "Thumbnail not found"}), 404
    finally:
        conn.close()

@app.route("/api/calls")
def get_calls():
    call_filter = request.args.get("filter", "all")
    sort_dir = request.args.get("sort", "desc")
    search = request.args.get("search", "").strip()
    
    conn = get_db()
    try:
        cursor = conn.cursor()
        params = []
        
        if call_filter == "most":
            # Group calls by participant JID to get most called
            query = """
                SELECT MIN(cl.id) as id, cl.jid, cl.from_me, MAX(cl.timestamp) as timestamp, 
                       cl.video_call, SUM(cl.duration) as duration, cl.call_result, 
                       SUM(cl.bytes_transferred) as bytes_transferred, cl.group_jid,
                       c.display_name as contact_name, ch.name as group_name, COUNT(cl.id) as call_count
                FROM calls cl
                LEFT JOIN contacts c ON cl.jid = c.jid
                LEFT JOIN chats ch ON cl.group_jid = ch.jid
                WHERE 1=1
            """
            if search:
                query += " AND (c.display_name LIKE ? OR cl.jid LIKE ? OR ch.name LIKE ?)"
                params.append(f"%{search}%")
                params.append(f"%{search}%")
                params.append(f"%{search}%")
                
            query += " GROUP BY cl.jid ORDER BY call_count DESC LIMIT 100"
        else:
            # Chronological call history
            query = """
                SELECT cl.id, cl.jid, cl.from_me, cl.timestamp, cl.video_call, cl.duration, cl.call_result, cl.bytes_transferred, cl.group_jid,
                       c.display_name as contact_name, ch.name as group_name
                FROM calls cl
                LEFT JOIN contacts c ON cl.jid = c.jid
                LEFT JOIN chats ch ON cl.group_jid = ch.jid
                WHERE 1=1
            """
            
            if call_filter == "missed":
                # Missed incoming calls
                query += " AND cl.from_me = 0 AND cl.call_result = 2"
            elif call_filter == "received":
                # Answered/Received incoming calls
                query += " AND cl.from_me = 0 AND cl.call_result != 2"
            elif call_filter == "outgoing":
                query += " AND cl.from_me = 1"
                
            if search:
                query += " AND (c.display_name LIKE ? OR cl.jid LIKE ? OR ch.name LIKE ?)"
                params.append(f"%{search}%")
                params.append(f"%{search}%")
                params.append(f"%{search}%")
                
            query += f" ORDER BY cl.timestamp {'DESC' if sort_dir == 'desc' else 'ASC'} LIMIT 100"
            
        cursor.execute(query, params)
        calls = [dict(row) for row in cursor.fetchall()]
        return jsonify(calls)
    finally:
        conn.close()

@app.route("/api/statuses")
def get_statuses():
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        query = """
            SELECT m.id, m.sender_jid, m.from_me, m.timestamp, m.message_type, m.text_data,
                   m.media_path, m.media_size, m.media_name, m.mime_type,
                   c.display_name as sender_name, ch.jid as chat_jid
            FROM messages m
            JOIN chats ch ON m.chat_id = ch.id
            LEFT JOIN contacts c ON m.sender_jid = c.jid
            WHERE ch.jid = 'status@broadcast'
            ORDER BY m.timestamp DESC
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        
        groups = {}
        for row in rows:
            sender = row["sender_jid"]
            if row["from_me"] == 1 or sender == "me":
                sender_jid = "me"
                sender_name = "My Status"
            else:
                sender_jid = sender
                sender_name = row["sender_name"] if row["sender_name"] else ("+" + sender.split("@")[0] if sender else "Unknown Contact")
                
            if sender_jid not in groups:
                groups[sender_jid] = {
                    "sender_jid": sender_jid,
                    "sender_name": sender_name,
                    "last_status_time": row["timestamp"],
                    "updates": []
                }
                
            groups[sender_jid]["updates"].append({
                "id": row["id"],
                "timestamp": row["timestamp"],
                "message_type": row["message_type"],
                "text_data": row["text_data"],
                "media_path": row["media_path"],
                "media_size": row["media_size"],
                "media_name": row["media_name"],
                "mime_type": row["mime_type"]
            })
            
        status_list = list(groups.values())
        status_list.sort(key=lambda x: x["last_status_time"], reverse=True)
        return jsonify(status_list)
    except Exception as e:
        print("Error fetching statuses:", e)
        return jsonify([])
    finally:
        conn.close()

@app.route("/api/search")
def search_messages():
    query_str = request.args.get("query", "").strip()
    chat_type = request.args.get("type", "all")
    jid_filter = request.args.get("jid", None)
    mtype_filter = request.args.get("mtype", "all")
    
    if not query_str:
        return jsonify([])
        
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        # Using SQLite FTS5 highlight function
        query = """
            SELECT m.id, m.chat_id, m.sender_jid, m.from_me, m.timestamp, m.message_type,
                   highlight(messages_fts, 1, '<mark class="highlight">', '</mark>') as highlighted_text,
                   ch.name as chat_name, ch.jid as chat_jid, ch.chat_type
            FROM messages m
            JOIN chats ch ON m.chat_id = ch.id
            JOIN messages_fts ON m.id = messages_fts.rowid
            WHERE messages_fts MATCH ?
        """
        params = [query_str]
        
        if jid_filter:
            query += " AND ch.jid = ?"
            params.append(jid_filter)
        elif chat_type == "groups":
            query += " AND ch.chat_type = 'group'"
        elif chat_type == "direct":
            query += " AND ch.chat_type = 'direct'"
            
        if mtype_filter != "all":
            query += " AND m.message_type = ?"
            params.append(mtype_filter)
            
        query += " ORDER BY m.timestamp DESC LIMIT 100"
        
        try:
            cursor.execute(query, params)
            results = [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            print(f"FTS5 Query failed: {e}")
            # Fallback to standard LIKE
            query_like = """
                SELECT m.id, m.chat_id, m.sender_jid, m.from_me, m.timestamp, m.message_type,
                       m.text_data as highlighted_text, ch.name as chat_name, ch.jid as chat_jid, ch.chat_type
                FROM messages m
                JOIN chats ch ON m.chat_id = ch.id
                WHERE m.text_data LIKE ?
            """
            params_like = [f"%{query_str}%"]
            if jid_filter:
                query_like += " AND ch.jid = ?"
                params_like.append(jid_filter)
            elif chat_type == "groups":
                query_like += " AND ch.chat_type = 'group'"
            elif chat_type == "direct":
                query_like += " AND ch.chat_type = 'direct'"
            if mtype_filter != "all":
                query_like += " AND m.message_type = ?"
                params_like.append(mtype_filter)
            query_like += " ORDER BY m.timestamp DESC LIMIT 100"
            
            cursor.execute(query_like, params_like)
            results = []
            for r in cursor.fetchall():
                d = dict(r)
                # Basic manual highlight
                text = d["highlighted_text"] or ""
                highlighted = re.sub(re.escape(query_str), f'<mark class="highlight">{query_str}</mark>', text, flags=re.IGNORECASE)
                d["highlighted_text"] = highlighted
                results.append(d)
    finally:
        conn.close()
    return jsonify(results)

@app.route("/api/stats")
def get_stats():
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        # 1. Basic counts
        cursor.execute("SELECT COUNT(*) FROM messages")
        total_messages = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM chats")
        total_chats = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM chats WHERE chat_type = 'group'")
        total_groups = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM contacts")
        total_contacts = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM calls")
        total_calls = cursor.fetchone()[0]
        
        # 2. Messages per Day (last 30 active days)
        cursor.execute("""
            SELECT strftime('%Y-%m-%d', timestamp/1000, 'unixepoch') as day, COUNT(*) as cnt 
            FROM messages 
            GROUP BY day 
            ORDER BY day DESC 
            LIMIT 30
        """)
        msgs_per_day = [{"day": r["day"], "count": r["cnt"]} for r in cursor.fetchall()]
        msgs_per_day.reverse()
        
        # 3. Messages per Month
        cursor.execute("""
            SELECT strftime('%Y-%m', timestamp/1000, 'unixepoch') as month, COUNT(*) as cnt 
            FROM messages 
            GROUP BY month 
            ORDER BY month DESC 
            LIMIT 12
        """)
        msgs_per_month = [{"month": r["month"], "count": r["cnt"]} for r in cursor.fetchall()]
        msgs_per_month.reverse()
        
        # 4. Most active contacts
        cursor.execute("""
            SELECT c.name, COUNT(m.id) as cnt 
            FROM messages m 
            JOIN chats c ON m.chat_id = c.id 
            WHERE c.chat_type = 'direct' 
            GROUP BY c.id 
            ORDER BY cnt DESC 
            LIMIT 10
        """)
        active_contacts = [{"name": r["name"], "count": r["cnt"]} for r in cursor.fetchall()]
        
        # 5. Most active groups
        cursor.execute("""
            SELECT c.name, COUNT(m.id) as cnt 
            FROM messages m 
            JOIN chats c ON m.chat_id = c.id 
            WHERE c.chat_type = 'group' 
            GROUP BY c.id 
            ORDER BY cnt DESC 
            LIMIT 10
        """)
        active_groups = [{"name": r["name"], "count": r["cnt"]} for r in cursor.fetchall()]
        
        # 6. Extract URLs for shared links
        cursor.execute("SELECT text_data FROM messages WHERE text_data LIKE '%http%' AND is_deleted = 0")
        texts = [r["text_data"] for r in cursor.fetchall() if r["text_data"]]
        url_pattern = re.compile(r'(https?://[^\s>]+)')
        all_urls = []
        for t in texts:
            matches = url_pattern.findall(t)
            for m in matches:
                # clean url
                url_clean = m.split('?')[0].strip('.,*()[]')
                all_urls.append(url_clean)
                
        top_urls = [{"url": k, "count": v} for k, v in Counter(all_urls).most_common(10)]
        
        # 7. Shared files
        cursor.execute("""
            SELECT media_name, COUNT(*) as cnt 
            FROM messages 
            WHERE media_name IS NOT NULL AND media_name != '' AND is_deleted = 0
            GROUP BY media_name 
            ORDER BY cnt DESC 
            LIMIT 10
        """)
        top_files = [{"filename": r["media_name"], "count": r["cnt"]} for r in cursor.fetchall()]
        
        # 8. Activity Heatmap
        cursor.execute("""
            SELECT CAST(strftime('%w', timestamp/1000, 'unixepoch') AS INTEGER) as dow, 
                   CAST(strftime('%H', timestamp/1000, 'unixepoch') AS INTEGER) as hour, 
                   COUNT(*) as cnt 
            FROM messages 
            GROUP BY dow, hour
        """)
        heatmap_data = []
        for r in cursor.fetchall():
            heatmap_data.append({
                "day": r["dow"], # 0=Sunday, 1=Monday...
                "hour": r["hour"], # 0-23
                "count": r["cnt"]
            })
            
        return jsonify({
            "total_messages": total_messages,
            "total_chats": total_chats,
            "total_groups": total_groups,
            "total_contacts": total_contacts,
            "total_calls": total_calls,
            "msgs_per_day": msgs_per_day,
            "msgs_per_month": msgs_per_month,
            "active_contacts": active_contacts,
            "active_groups": active_groups,
            "top_urls": top_urls,
            "top_files": top_files,
            "heatmap": heatmap_data
        })
    finally:
        conn.close()

# shared files gallery endpoint
@app.route("/api/chat/<jid>/media")
def get_shared_media(jid):
    mtype = request.args.get("type", "all") # image, video, audio, document
    
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM chats WHERE jid = ?", (jid,))
        row = cursor.fetchone()
        if not row:
            return jsonify([])
        chat_id = row["id"]
        
        query = """
            SELECT id, message_type, timestamp, media_path, media_size, media_name, mime_type
            FROM messages
            WHERE chat_id = ? AND media_path IS NOT NULL AND is_deleted = 0
        """
        params = [chat_id]
        
        if mtype == "image":
            query += " AND message_type = 'image'"
        elif mtype == "video":
            query += " AND message_type = 'video'"
        elif mtype == "audio":
            query += " AND message_type = 'audio'"
        elif mtype == "document":
            query += " AND message_type = 'document'"
            
        query += " ORDER BY timestamp DESC"
        cursor.execute(query, params)
        media_list = [dict(r) for r in cursor.fetchall()]
        return jsonify(media_list)
    finally:
        conn.close()

@app.route("/api/chat/<jid>/ai-analysis")
def get_ai_analysis(jid):
    conn = get_db()
    try:
        cursor = conn.cursor()
        
        # Get chat details
        cursor.execute("SELECT id, name FROM chats WHERE jid = ?", (jid,))
        chat_row = cursor.fetchone()
        if not chat_row:
            return jsonify({"error": "Chat not found"}), 404
        chat_id = chat_row["id"]
        chat_name = chat_row["name"]
        
        # Fetch all text messages for this chat in chronological order
        # Limit to 2000 messages to prevent token context overflow and keep API response fast
        cursor.execute("""
            SELECT m.timestamp, m.from_me, m.text_data, c.display_name as sender_name, m.sender_jid
            FROM messages m
            LEFT JOIN contacts c ON m.sender_jid = c.jid
            WHERE m.chat_id = ? AND m.is_deleted = 0
              AND (m.message_type = 'text' OR (m.text_data IS NOT NULL AND m.text_data != ''))
            ORDER BY m.timestamp ASC
            LIMIT 2000
        """, (chat_id,))
        
        chat_lines = []
        for r in cursor.fetchall():
            ts = r["timestamp"]
            # Convert timestamp ms to readable datetime string
            dt_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ts / 1000))
            from_me = r["from_me"]
            sender = "Victim (Me)" if from_me == 1 else (r["sender_name"] if r["sender_name"] else ("+" + r["sender_jid"].split("@")[0] if r["sender_jid"] else "Other"))
            text = r["text_data"] or ""
            chat_lines.append(f"[{dt_str}] {sender}: {text}")
            
        chat_data = "\n".join(chat_lines)
        if not chat_data.strip():
            return jsonify({
                "risk_score": 0,
                "risk_reasoning": "This chat has no text messages available to analyze.",
                "executive_summary": f"No conversation logs found for chat with {chat_name}.",
                "participants": [],
                "extracted_entities": {
                    "phone_numbers": [],
                    "emails": [],
                    "upi_ids": [],
                    "account_numbers": [],
                    "urls": [],
                    "names": [],
                    "dates": [],
                    "monetary_amounts": []
                },
                "suspicious_patterns": [],
                "timeline": []
            })
            
        # Call Groq AI Responses API
        response_text = analyze_chat(chat_data)
        
        # Clean up response format
        clean_text = response_text.strip()
        if clean_text.startswith("```"):
            start = clean_text.find("{")
            end = clean_text.rfind("}")
            if start != -1 and end != -1:
                clean_text = clean_text[start:end+1]
                
        try:
            report_data = json.loads(clean_text)
        except Exception as e:
            print("Failed to parse JSON response:", e)
            report_data = {
                "risk_score": 50,
                "risk_reasoning": "Failed to parse structured JSON from AI response. Displaying raw output text.",
                "executive_summary": response_text,
                "participants": [],
                "extracted_entities": {
                    "phone_numbers": [],
                    "emails": [],
                    "upi_ids": [],
                    "account_numbers": [],
                    "urls": [],
                    "names": [],
                    "dates": [],
                    "monetary_amounts": []
                },
                "suspicious_patterns": [],
                "timeline": []
            }
            
        return jsonify(report_data)
    finally:
        conn.close()

@app.route("/logo.png")
def get_logo():
    logo_path = os.path.join(BASE_DIR, "logo.png")
    if os.path.exists(logo_path):
        return send_file(logo_path, mimetype="image/png")
    return "", 404

if __name__ == "__main__":
    ensure_assets()
    app.run(host="127.0.0.1", port=5000, debug=True)
