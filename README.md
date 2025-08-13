# Instagram Follow Compare

A small Flask app that compares your Instagram **followers** vs **following** using authenticated HTTP GET requests to Instagram's (undocumented) endpoints. It lists non-mutual accounts: who you follow that doesn't follow you back, and who follows you that you don't follow back.

**Important:** This tool is for **personal use only**. It requires your Instagram `sessionid` cookie to authenticate requests. Treat that cookie like a password and never share it or commit it.

---

## Features
- Fetch followers and following lists via authenticated GET requests.
- Supports username or numeric user ID input.
- Handles pagination, polite delays and basic backoff on rate limits.
- Simple web UI (Flask) that shows non-mutuals.
- CSV export can be added easily.

---

## Quickstart (Windows — recommended)

> Use PowerShell for the cleanest experience on Windows.

**1. Clone the repo.**

**2. Install Python & dependencies:**
```bash
python3 -m venv venv
source venv/bin/activate       # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

**3. Export your Instagram ds_user_id, csrftoken and sessionid.**

In Chrome / Edge:

Log in to Instagram in your browser.

Press F12 (Developer Tools) → go to the Application tab.

Under Cookies → https://www.instagram.com, find the values mentioned above.

Double-click its Value, copy it.

**4. Run the Flask app:**

```bash
python app.py
```

**5. Use the web interface**

    Open your browser to ↗ http://127.0.0.1:5000/.

    You’ll see a form:

        IG Username (your ds_user_id),

        sessionid (paste that cookie value),

        csrftoken can be left empty (optional).

    Press Compare.

The app will run HTTP GET requests to Instagram's private endpoints (via your authenticated session), then show two lists:

    Accounts you follow that don’t follow you back,

    Accounts following you that you don’t follow back.

**6. Interpreting results**

    You'll see two UL lists:
    Not following back (you follow them)
    You don’t follow back (they follow you)