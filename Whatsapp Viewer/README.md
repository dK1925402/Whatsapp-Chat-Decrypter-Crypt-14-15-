# WhatsApp Chat Viewer & AI Analytics Dashboard

A Flask-based web application to visualize, search, and analyze WhatsApp databases decrypted from Android backups. The dashboard parses contacts, messages, thumbnails, and includes Groq LLM-powered AI forensic chat analysis.

---

## 📂 Working Structure

```text
Whatsapp Viewer/
├── app.py                  # Flask web server (routing, API endpoints, web sockets/requests)
├── parser.py               # Database compiler (converts raw msgstore.db -> optimized archive.db)
├── ai.py                   # Groq API client for forensic & investigative AI reports
├── requirements.txt        # Web app python package dependencies
├── msgstore.db             # Decrypted WhatsApp SQLite database (source database)
├── archive.db              # [Generated] Compiled & optimized database for dashboard queries
├── logo.png                # Dashboard application brand assets
├── templates/
│   └── index.html          # Main single-page interactive UI (Bootstrap, Alpine.js, HTMX)
├── static/                 # Offline cached libraries (Bootstrap, HTMX, Alpine, Chart.js)
│   ├── css/
│   └── js/
└── WhatsApp/               # Media and contact attachments directory
    ├── thumbnails/         # Image and video thumbnails for display
    └── vCards/             # Contact .vcf files parsed for mapping JIDs to contact names
```

### File Details
* **`app.py`**: The server controller. Handles HTTP requests, exposes JSON APIs for Alpine.js/HTMX, and manages a background thread to compile the database if not present.
* **`parser.py`**: Reads `msgstore.db`, matches contacts from VCF cards in `WhatsApp/vCards/` and media thumbnails in `WhatsApp/thumbnails/`, and writes the compiled/normalized tables into `archive.db`.
* **`ai.py`**: Integrates with the Groq API (using the OpenAI SDK) to send chat chunks and retrieve structured risk, sentiment, entity, and timeline reports.
* **`templates/index.html`**: A highly interactive UI built with HTMX (for dynamic partial updates), Alpine.js (for reactive frontend state), and Chart.js (for chat message volume timelines).

---

## 🛠️ Requirements & Setup

1. **Python**: Python 3.8+ recommended.
2. **Install Dependencies**:
   Install all required libraries via pip:
   ```bash
   pip install -r requirements.txt
   ```
3. **Groq API Key Configuration**:
   In `ai.py`, an API key is preconfigured. To use your own API key or customize the endpoints, open `ai.py` and modify the `api_key` and `base_url` values.

---

## 🚀 How to Use

### Step 1: Prepare Database Files
Make sure to place the decrypted WhatsApp database in this folder:
* Place the decrypted **`msgstore.db`** file directly in the `Whatsapp Viewer/` directory.
* *(Optional)* Place any exported contact files (`.vcf`) in `WhatsApp/vCards/` and media thumbnails in `WhatsApp/thumbnails/` to view contact details and chat attachments.

### Step 2: Launch the Viewer Server
Start the Flask application server:
```bash
python app.py
```

Upon launching, the app will:
1. Automatically download CDN assets (Bootstrap, HTMX, Alpine.js, Chart.js) to the `static/` directory if they are missing (supporting fully offline browsing).
2. Check if the compiled `archive.db` database exists. If not, it will run the compilation in the background.

### Step 3: Open the Dashboard
Open your web browser and navigate to:
```text
http://localhost:5000
```

### Step 4: Explore and Analyze
* **Browse Chats**: Use the sidebar to select individual contacts or group chats.
* **Search Messages**: Use the live filter tools to search by text, keyword, or date.
* **Inspect Entities**: View links, numbers, files, and addresses automatically categorized.
* **Run AI Analysis**: Select a chat and click **AI Analysis** to trigger the Groq model (`llama-3`) to identify suspicious patterns, timeline chronologies, risk scores, and extracted entities.
