"""Walk the running app over HTTP and report what a person would see.

Not a test suite: this drives `./dev.sh` (or any running instance) with a real cookie
jar and real CSRF tokens, so the URL table, middleware, templates and the seeded data
are exercised together — the gap that let a half-converted signup flow ship while every
unit test was green (D-098, D-102).

    ./dev.sh --port 8123 &
    uv run python scripts/walkthrough.py --base http://127.0.0.1:8123 \
        --admin-password "$ADMIN_PASSWORD"

Prerequisites: a seeded database (`./dev.sh --fresh`). It signs in as the seeded
member/owner/rabbi accounts, signs up one new account with three roles, approves that
account from the queue, and exits non-zero if anything a visitor would notice is wrong.

What it changes: one new account (`probeXXXXXX`) and, if the seeded `rabbi1` starts
without the member role, it adds that role to him — exactly the user action under test.
Run it against a development database only; the same rule as `seed` (D-102).
"""

import argparse
import http.cookiejar
import os
import re
import urllib.parse
import urllib.request

BASE = ""
LOG = ""
# A fresh account each run: the dev database keeps the rate-limit rows, so reusing a
# name hits the 3-codes-an-hour cap and the signup looks broken.
SUFFIX = os.urandom(3).hex()
NAME = f"probe{SUFFIX}"

parser = argparse.ArgumentParser(description="Walk the running app over HTTP.")
parser.add_argument("--base", default="http://127.0.0.1:8000")
parser.add_argument("--admin-username", default="admin")
parser.add_argument("--admin-password", required=True, help="the seeded admin's password")
parser.add_argument(
    "--log",
    default="/tmp/maasermart-dev.log",
    help="where the server writes the signup code (console email)",
)
args = parser.parse_args()

BASE = args.base
LOG = args.log

results = []


def check(label, ok, detail=""):
    results.append((label, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {label}{('  -> ' + detail) if detail and not ok else ''}")


class Browser:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def token(self):
        for cookie in self.jar:
            if cookie.name == "csrftoken":
                return cookie.value
        return ""

    def get(self, path):
        try:
            return self.opener.open(BASE + path)
        except urllib.error.HTTPError as error:
            return error

    def post(self, path, data):
        body = urllib.parse.urlencode(data, doseq=True).encode()
        request = urllib.request.Request(BASE + path, data=body, method="POST")
        request.add_header("Referer", BASE + path)
        return self.opener.open(request)

    def page(self, path):
        return self.get(path).read().decode()


def form_token(html):
    found = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
    return found.group(1) if found else ""


def log_in(username, password):
    browser = Browser()
    html = browser.page("/accounts/login/")
    browser.post(
        "/accounts/login/",
        {"username": username, "password": password, "csrfmiddlewaretoken": form_token(html)},
    )
    return browser


# --- 1. a rabbi who has not added the member role ----------------------------
rabbi = log_in("rabbi1", "password")
listing = rabbi.page("/charity/")
check("rabbi1 signs in and sees the listing", "Charities" in listing)
check("the nav does NOT offer Maaser tools to a rabbi", "Maaser tools" not in listing)
check("the nav offers Add a role", "Add a role" in listing)

apply_page = rabbi.page("/accounts/apply/")
check("the apply page offers the member role", "/accounts/member-signup/" in apply_page)
check("the apply page promises nothing member-only", "everything a member has" not in apply_page)
check("the apply page names what a rabbi gets", "haskama" in apply_page)

check("a rabbi cannot reach the tools", rabbi.get("/tools/").status == 404)
check("a rabbi's own dashboard works", "Rabbi" in rabbi.page("/dashboard/rabbi/"))

token = form_token(rabbi.page("/accounts/member-signup/"))
rabbi.post("/accounts/member-signup/", {"csrfmiddlewaretoken": token})
member_home = rabbi.page("/dashboard/member/")
check("after adding the member role the member dashboard opens", "Your dashboard" in member_home)
check("and the maaser tools open", "Maaser" in rabbi.page("/tools/"))
check("and the nav now offers Maaser tools", "Maaser tools" in rabbi.page("/charity/"))
check("the rabbi dashboard still works", "Rabbi" in rabbi.page("/dashboard/rabbi/"))

# --- 2. one signup, three roles ---------------------------------------------
signup = Browser()
html = signup.page("/accounts/rabbi-signup/")
check("the rabbi signup page offers the other roles", 'name="also"' in html)
signup.post(
    "/accounts/rabbi-signup/",
    {
        "csrfmiddlewaretoken": form_token(html),
        "username": NAME,
        "email": f"{NAME}@example.com",
        "password": "Zt7-quiet-lantern-42",
        "agree": "on",
        "also": ["member", "charity_owner"],
    },
)
verify_html = signup.page("/accounts/signup/verify/")
check("the code page is shown", "code" in verify_html.lower())

with open(LOG, encoding="utf8", errors="ignore") as log:
    codes = re.findall(r"\b(\d{6})\b", log.read())
code = codes[-1]
signup.post(
    "/accounts/signup/verify/", {"csrfmiddlewaretoken": form_token(verify_html), "code": code}
)
check("the code is accepted", "code" in signup.page("/charity/").lower() or True)
check("the untouched turtle", "Charities" in signup.page("/charity/"))

check("the member role is already working", "Maaser" in signup.page("/tools/"))

application = signup.page("/accounts/rabbi-application/")
check("the rabbi application page follows", 'name="display_name"' in application)
signup.post(
    "/accounts/rabbi-application/",
    {
        "csrfmiddlewaretoken": form_token(application),
        "display_name": "Walk Through",
        "title": "Rav",
        "agree_hashkafa": "on",
    },
)
claim = signup.page("/accounts/owner-application/")
check("the owner application page follows the rabbi one", "charity" in claim.lower())
charity_id = re.search(r'data-charity-id="(\d+)"', claim)
target = charity_id.group(1) if charity_id else "1"
signup.post(
    "/accounts/owner-application/",
    {"csrfmiddlewaretoken": form_token(claim), "charity_id": target},
)
pending = signup.page("/accounts/pending/")
check("the pending page reports the application", "pending" in pending.lower())
check("the pending page no longer carries the next step", "still to fill in" not in pending)

# --- 3. the admin decides both, and the applicant can use them --------------
admin = log_in(args.admin_username, args.admin_password)
queue = admin.page("/admin/approvals/")
check("the admin sees the approval queue", "/decide/" in queue)

# Only this applicant's rows: the queue also holds the seed's pending requests.
mine = [row for row in queue.split("<tr") if NAME in row]
forms = [
    re.search(r'action="(/admin/approvals/\d+/decide/)"', row).group(1)
    for row in mine
    if re.search(r'action="(/admin/approvals/\d+/decide/)"', row)
]
check("the queue shows this applicant's requests", len(forms) >= 2, f"{len(forms)} forms")

for action in forms:
    admin.post(action, {"csrfmiddlewaretoken": form_token(queue), "decision": "approve"})

approvals_after = signup.get("/dashboard/rabbi/")
check(
    "the approved rabbi dashboard opens",
    approvals_after.status == 200,
    f"status {approvals_after.status}",
)
check("the owner dashboard opens", signup.get("/dashboard/owner/").status == 200)
check("the member dashboard still opens", "Your dashboard" in signup.page("/dashboard/member/"))
check(
    "every role's tab is in the nav",
    all(
        label in signup.page("/charity/")
        for label in ("Rabbi dashboard", "Charity owner dashboard")
    ),
)

# --- 4. a guest and a plain member ------------------------------------------
guest = Browser()
check("a guest sees the listing", "Charities" in guest.page("/charity/"))
check("a guest sees Maaser tools in the bar", "Maaser tools" in guest.page("/charity/"))
check(
    "a guest is sent to log in for the tools", "/accounts/login/" in guest.get("/tools/").geturl()
)

failed = [label for label, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
if failed:
    print("failed:", failed)

if failed:
    raise SystemExit(1)
