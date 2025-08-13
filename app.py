# app.py — hardened version
from flask import Flask, request, render_template
import requests, time, re, traceback

app = Flask(__name__)
BASE = "https://i.instagram.com/api/v1"
# mobile UA tends to work for private endpoints; you can change as needed
UA = "Instagram 155.0.0.37.107 Android"

def init_session(sessionid, csrftoken=None):
    sess = requests.Session()
    sess.headers.update({
        "User-Agent": UA,
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.instagram.com/",
    })
    # set cookies on .instagram.com domain
    sess.cookies.set("sessionid", sessionid, domain=".instagram.com")
    if csrftoken:
        sess.cookies.set("csrftoken", csrftoken, domain=".instagram.com")
    return sess

def debug_snippet(resp):
    # return short snippet safe for diagnostics (no cookies)
    try:
        text = resp.text or ""
    except Exception:
        text = "<no body>"
    snippet = text[:800].replace("\n"," ").replace("\r"," ")
    ctype = resp.headers.get("content-type", "")
    return f"status={resp.status_code} content-type={ctype} snippet={snippet!r}"

def get_user_id(sess, username_or_id):
    """
    Accepts either username (str with letters) or numeric user id.
    Returns numeric id (str) or raises ValueError with helpful message.
    """
    # if user passed a numeric id already, use it
    if isinstance(username_or_id, str) and username_or_id.isdigit():
        return username_or_id

    username = username_or_id.strip()
    # 1) try JSON endpoint that's still used: ?__a=1&__d=dis
    url = f"https://www.instagram.com/{username}/?__a=1&__d=dis"
    try:
        r = sess.get(url, timeout=15)
    except Exception as e:
        raise ValueError(f"Network error fetching {url}: {e}")

    if r.status_code == 200:
        # try parse JSON safely
        try:
            data = r.json()
            # common structure: data['graphql']['user']['id']
            uid = None
            if isinstance(data, dict):
                graphql = data.get("graphql") or data.get("data")
                if isinstance(graphql, dict):
                    user = graphql.get("user")
                    if isinstance(user, dict):
                        uid = user.get("id")
            if uid:
                return str(uid)
        except ValueError:
            # not JSON — fallthrough to HTML parsing below after logging
            # debug snippet included in error path
            pass
    else:
        # non-200 — sometimes returns 429 / 403 / redirect -> debug
        raise ValueError(f"Failed to fetch JSON profile for {username}. {debug_snippet(r)}")

    # 2) fallback: fetch profile HTML and try to extract numeric id
    url_html = f"https://www.instagram.com/{username}/"
    try:
        r2 = sess.get(url_html, timeout=15)
    except Exception as e:
        raise ValueError(f"Network error fetching profile HTML {url_html}: {e}")

    if r2.status_code != 200:
        raise ValueError(f"Profile HTML fetch returned non-200: {debug_snippet(r2)}")

    html = r2.text or ""
    # common patterns — try several
    m = re.search(r'profilePage_(\d+)', html)
    if m:
        return m.group(1)
    m = re.search(r'"owner":\s*\{\s*"id"\s*:\s*"(\d+)"', html)
    if m:
        return m.group(1)
    m = re.search(r'"id"\s*:\s*"(\d+)"\s*,\s*"username"\s*:\s*"' + re.escape(username) + r'"', html)
    if m:
        return m.group(1)

    # nothing matched — return helpful debug
    raise ValueError(f"Couldn't extract numeric id from profile HTML. {debug_snippet(r2)}")

def fetch_list(sess, user_id, list_type="followers", max_pages=200, delay=1.0):
    """
    Fetch followers/following via private endpoint.
    Returns a set of usernames. Raises ValueError on unrecoverable errors.
    """
    endpoint = f"{BASE}/friendships/{user_id}/{list_type}/"
    params = {"count": 50}
    usernames = []
    next_max_id = None
    page = 0
    backoff = 1.0
    while page < max_pages:
        if next_max_id:
            params["max_id"] = next_max_id
        try:
            r = sess.get(endpoint, params=params, timeout=20)
        except Exception as e:
            raise ValueError(f"Network error requesting {endpoint}: {e}")

        if r.status_code == 200:
            try:
                data = r.json()
            except ValueError:
                raise ValueError(f"Expected JSON from {endpoint} but got HTML. {debug_snippet(r)}")
            users = data.get("users", [])
            for u in users:
                uname = u.get("username")
                if uname:
                    usernames.append(uname)
            next_max_id = data.get("next_max_id")
            # reset backoff after successful page
            backoff = 1.0
            page += 1
            if not next_max_id:
                break
            time.sleep(delay)
            continue

        # handle rate limits / transient failures
        if r.status_code in (429, 503, 502, 504):
            # exponential backoff
            time.sleep(backoff)
            backoff = min(backoff * 2, 30)
            # try again same page
            continue

        # other non-200 -> error with snippet
        raise ValueError(f"Error fetching {list_type} page: {debug_snippet(r)}")

    return set(usernames)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        username_or_id = request.form["username"].strip()
        sessid = request.form["sessionid"].strip()
        csrftk = request.form.get("csrftoken", "").strip() or None
        if not username_or_id or not sessid:
            return "username and sessionid are required", 400

        sess = init_session(sessid, csrftk)
        try:
            uid = get_user_id(sess, username_or_id)
        except Exception as e:
            # show friendly error and the reason (safe snippet)
            tb = traceback.format_exc(limit=1)
            return render_template("error.html", message=str(e), trace=tb), 400

        try:
            followers = fetch_list(sess, uid, "followers")
            following = fetch_list(sess, uid, "following")
        except Exception as e:
            tb = traceback.format_exc(limit=1)
            return render_template("error.html", message=str(e), trace=tb), 400

        not_following_back = sorted(following - followers)
        you_dont_follow_back = sorted(followers - following)
        return render_template("results.html",
            username=username_or_id,
            followers_count=len(followers),
            following_count=len(following),
            not_following_back=not_following_back,
            you_dont_follow_back=you_dont_follow_back
        )
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True)
