# WhatsApp Chat Forensic Ecosystem: Decrypter & Viewer

A two-part software suite designed to extract, decrypt, index, and analyze WhatsApp databases from Android backup files. 

The ecosystem consists of:
1. **Command Line Tool (Decrypter)**: A command-line utility to extract WhatsApp key files from Android devices and decrypt database files (`.crypt14` / `.crypt15`) into a standard SQLite database.
2. **WhatsApp Viewer (Web Dashboard)**: An interactive Flask-based web application to query, search, graph chat timelines, and run AI-powered forensic analysis using LLMs.

---

## 📂 System Directory Structure

```text
coding/
├── Command line tool/
│   ├── main.py                # Interactive CLI decrypter tool
│   ├── requirements.txt       # Dependencies for decrypter CLI
│   ├── README.md              # Unified project documentation (This file)
│   ├── encrypted_backup.key   # [Generated] 256-bit WhatsApp encryption key
│   └── msgstore.db            # [Generated] Decrypted WhatsApp SQLite database
│
├── Whatsapp Viewer/
│   ├── app.py                  # Flask dashboard web server
│   ├── parser.py               # Database compiler (raw db -> index archive.db)
│   ├── ai.py                   # Groq API client for forensic reports
│   ├── requirements.txt        # Flask & AI libraries dependencies
│   ├── msgstore.db             # Decrypted database copied from decrypter tool
│   ├── archive.db              # [Generated] Optimized indexed database for viewer queries
│   ├── templates/index.html    # Interactive single-page dashboard UI
│   ├── static/                 # Offline cached libraries (Bootstrap, Alpine.js, HTMX)
│   └── WhatsApp/               # Directory for user attachments, VCF vCards, and thumbnails
```

---

## 🛠️ Step 1: Installation & Setup

You must install the prerequisites for both tools. You can install them separately per directory.

### 1. Command Line Tool Installation
Navigate to the `Command line tool` directory and install its dependencies:
```bash
cd "Command line tool"
pip install -r requirements.txt
```
*Note: This installs `whatsapp-chat-exporter` (for cryptographic decryption binaries) and `wakdbe` (for Android ADB key extraction).*

### 2. WhatsApp Viewer Installation
Navigate to the `Whatsapp Viewer` directory and install its web dependencies:
```bash
cd "../Whatsapp Viewer"
pip install -r requirements.txt
```
*Note: This installs Flask, SQLAlchemy, Pillow, vobject, requests, and the openai SDK.*

---

## 🚀 Step 2: Extracting & Decrypting (CLI Tool)

Launch the interactive decrypter terminal menu:
```bash
cd "Command line tool"
python main.py
```

### Menu Options:
1. **Extract key from phone (Option 2)**:
   - Connect your Android phone to the PC via USB.
   - Enable **USB Debugging** (go to Settings -> About Phone -> tap *Build Number* 7 times. Then go to Settings -> Developer Options -> toggle *USB Debugging* ON).
   - Authorize the connection on your phone when prompted.
   - Run the script and let it install the extraction package to retrieve `encrypted_backup.key`.
2. **Decrypt Chat with key (Option 1)**:
   - Provide the path to your encrypted file (e.g., `C:\Users\drake\Downloads\msgstore.db.crypt15`).
   - Paste the 64-character hexadecimal encryption key (or load it from the extracted `encrypted_backup.key` file).
   - The tool will output a clean, unencrypted **`msgstore.db`** file in the same folder.

---

## 📊 Step 3: Visualizing & Analyzing (Web App)

Once you have successfully generated your decrypted database:

1. **Copy the Decrypted Database**:
   Copy the generated `msgstore.db` from the `Command line tool` folder into the `Whatsapp Viewer` folder.
2. **Set up AI Configurations (Optional)**:
   Open [ai.py](file:///c:/Users/drake/OneDrive/Desktop/coding/Whatsapp%20Viewer/ai.py) and modify the `api_key` and `base_url` variables if you want to use your own Groq API keys.
3. **Run the Dashboard Web Server**:
   ```bash
   cd "../Whatsapp Viewer"
   python app.py
   ```
4. **Browse the Dashboard**:
   Open your browser and navigate to `http://localhost:5000`. The server will:
   - Automatically compile `msgstore.db` into an optimized SQLite `archive.db` index.
   - Cache required visual CSS/JS libraries locally (supporting complete offline use).
   - Display a visual interface with search, timelines, file entity extraction, and live LLM threat profiling audits.

---

## ⚠️ Known Limitations & Compatibility

*   **Android Key Extraction Compatibility**: The automated ADB backup exploit is restricted to legacy Android OS releases (Android 7 up to 11/12). Modern Android 13+ devices require root permissions to extract the key directory.
*   **Database Schema Versioning**: Schema layouts frequently update. While the tool tries to check legacy vs newer schemas, major structural changes in WhatsApp database updates could cause parsing exceptions.
*   **AI Context Limits**: Analyzing extremely long chat histories might exceed the token limits of Groq models, resulting in API payload errors.
*   **Privacy Warning**: Sending chat snippets to the Groq LLM API sends private conversations to external cloud servers. Do not use the AI feature on highly confidential/sensitive databases if strict compliance is required.
