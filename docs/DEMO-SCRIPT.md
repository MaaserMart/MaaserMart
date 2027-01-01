# MaaserMart final video script

Three people, about 15 minutes each. **SAY** is spoken (use your own words if they
come out easier). **SHOW** is what to put on screen. **DO** is what to click or type.

**[CUT FOR 30]** marks what to drop if the video has to be 30 minutes.

| Who | Tells the story of |
|---|---|
| **Shaul Khayyat** | Finding a charity: the list, search, filters, sort, the charity page, recommendation rules, support, maaser tools, the chatbot, production |
| **Yosef Wolf** | Who you are: signup, login, roles, approvals, adding and editing charities, dashboards, navigation, Railway |
| **Benjamin Yazdi** | What you did: reviews, history, the member dashboard, and the AWS setup |

## Before you record

We demo on the live site: **https://maasermart-production.up.railway.app**

- **Open it 5 minutes early.** It sleeps when nobody uses it and takes a few
  minutes to wake. Keep a tab open.
- **Accounts:** have a member, an owner, a rabbi and the admin ready, and check
  that you can log in to each one.
- **Email is real.** Signup codes arrive in your inbox. Each live signup needs an
  address that has no account yet. The limits are 3 emails an hour per inbox
  (`+` aliases count as the same inbox) and 5 signups an hour per network.
- **The chatbot is real.** Each question costs a little money, and there's a
  limit of 30 a day. Try one before recording.
- **Everything you change is public.** Reviews, haskamos, new charities, edits
  and tickets stay on the site. Use sensible text, and remove test data at
  `/django-admin/` afterwards if you want it gone.
- Use a normal window and a private window, so two people can be logged in.
- Code is shown from your editor. Big font. Don't show `.env`.

---

# Part 1: Shaul. "I have money to give. Now what?"

## Cold open (1 min)

**SHAUL, SAY:**
Quick question. You want to give maaser, a tenth of what you earn, to charity.
Where do you find a good one? A flyer? A guy at shul? Your cousin's WhatsApp
status?

We built MaaserMart. It's a shop window for charities, except nothing is for
sale. You browse, filter by what you care about, see which rabbis endorse a
place, read reviews, and it even tracks how much maaser you still owe.

I'm Shaul. With me are Yosef and Benjamin.

## The rules of the game (2 min)

**SHOW:** `docs/design.docx`, Goals and Constraints.

**SHAUL, SAY:**
Before any code, here's what our design document told us we were playing with.
Three college students. Four months. Around two hundred dollars a year. It must
use AWS: the database, plus at least one more service.

And the goals: build fast, keep it cheap, keep it private, keep an audit trail,
make it easy to use.

So the big choice was a **modular monolith**. One program, so there's one thing
to run and pay for. But inside it, nine separate apps, like nine rooms with
doors. We considered microservices and said no: three students don't need a
distributed system to debug at 2 a.m.

**SHOW:** the `apps/` folder.

**SAY:** Accounts, charities, events, approvals, support, tools,
recommendations, chatbot, dashboards. Django builds the pages on the server,
with HTMX and a bit of plain JavaScript instead of React, and PostgreSQL
underneath.

When reality disagreed with the design, we wrote it down. `docs/DECISIONS.md`
has 141 entries. It's our diary, but with fewer feelings.

## Show me the shop (3 min)

**DO:** open `/charity/` logged out.

**SAY:** No account needed to browse. These are real organizations.

**DO:** search `tomchei`.

**SAY:** Tomchei Shabbos in three places, and Tomchei Yosef Tzvi.

**DO:** search `tomch`. Then open Advanced search, turn on **Full words only**,
and search again.

**SAY:** Half a word works by default. Turn on full words and "tomch" finds
nothing, because it isn't a word. The other switch searches the tagline too.

**DO:** clear the search. Pick a location filter, then add a cause filter.

**SAY:** Two places means "either one". A place and a cause means "both". So:
Lakewood or Toronto, **and** food.

**DO:** change the sort. Then add `?page_size=5` to the address and go to page 2.

**SAY:** Now look at the address bar. The search, filters, sort and page are all
in there. Send me the link and I see exactly what you see. Remember that,
because it's the secret of the whole page.

## Under the hood, from the inside out (4 min)

**SHOW:** `apps/charities/models.py`, `Charity`.

**SHAUL, SAY:**
Let's start in the very middle: one charity. Name, tagline, description, image,
causes, locations. And one quiet field, `is_visible`. A new charity is born
hidden. Nobody sees it until an admin says yes. Yosef will introduce you to the
bouncer.

Notice what's **not** here. No average rating, no view count. The design said:
don't store what you can calculate, because stored copies go stale. So we
calculate them.

**SHOW:** `filters.py`, `sorting.py`, `search.py`.

**SAY:** One step out. Three small files, one for each question: what to hide,
what order, what words. Each one knows how to read itself from the address bar.
Nonsense in the address gets ignored, not an error page.

**SHOW:** `state.py`, `PageState`.

**SAY:** `PageState` packs all three plus the page number into one object that
can't be changed. "Next page" means a copy with one number different. And if you
ask for a million per page, it hears "one hundred".

**SHOW:** `repositories.py`, `page_and_count`.

**SAY:** Next ring: the repository. It's the part that talks to the database,
like the one person allowed in the stockroom. It gets the rows and the total
together, so the count on top matches the list underneath.

**SHOW:** `services/listing.py`, `list_charities`.

**SAY:** Next: the service. "Here's the state, give me the page." Ask for page
99 of 4 and you get page 4.

**SHOW:** `views.py`, `listing`, then the template.

**SAY:** And the outer skin: the view reads the address, calls the service, and
hands the result to a template. Data, rules, repository, service, view, screen.
Like an onion, but it only makes you cry when a test fails.

**DO:** click a charity.

**SAY:** The charity page: outside links, which we count when clicked, causes,
locations, how many times people have interacted with it, rabbi endorsements,
reviews, and a Report button. The Edit button shows only for the owner or an
admin.

## Guess the recommendation (2 min)

**SHOW:** `apps/recommendations/services.py`, `recommend_for`.

**SHAUL, SAY:**
Game time. You've looked at charities ten times. Two of those were Charity A.
Is A recommended because you keep looking at it?

**YOSEF:** Yes!

**SHAUL:** No! The rule is **more than** 20 percent, and two out of ten is
exactly 20. Three gets you in.

There are three tiers, strongest first. One: a charity you keep coming back to,
over 20 percent. Two: the same cause **and** the same place together, over 30.
Three: the same cause **or** the same place, over 40. With fewer than three
visits we stay quiet instead of guessing.

No black box, no AI. You can work it out with a pencil. Anything you rejected
never comes back, and every run is written to its own audit log.

**[CUT FOR 30]**
**SHOW:** `tests/unit/test_recommendations.py` and
`test_recommendation_thresholds.py`.

**SAY:** That "exactly 20 percent" trap is the kind of thing tests are for.

## Doors between rooms (1 min)

**SHOW:** `tests/unit/test_app_boundaries.py`.

**SHAUL, SAY:**
I promised nine rooms with doors. The door is `services.py`. One app may knock
on another app's services. It may not climb in the window and grab its database
tables.

Promises are nice. This test reads every app file and fails the build if anyone
climbs in the window.

## Help, maaser, and the assistant (2 min)

**DO:** as your member, open `/tools/`. Add income of 1000, add a donation of 40,
open the maaser page.

**SAY:** A thousand in, so maaser is a hundred. Forty given, sixty to go. Give
extra and it shows zero, never a negative number. (If your account already has
entries, the numbers will differ. Read what's on screen.)

**DO:** open `/support/help/` and send a ticket. Log in as admin in the private
window and open `/admin/tickets/`.

**SAY:** The user chooses whether a technical supporter may see it. The admin
can reply or close it.

**DO:** open **Ask the assistant** and ask "Where can I give food in Lakewood?"

**SAY:** This is a real model. It can search our charities and look up your own
maaser. The question goes into a queue and a background worker answers it, so a
slow answer never freezes the site. There's a daily limit of 30, because real
questions cost real money.

## Going live (1 min) **[CUT FOR 30]**

**SHOW:** `config/settings/prod.py`, then `start.sh`.

**SHAUL, SAY:**
Production is paranoid on purpose. With a weak secret key, no allowed hosts, or
a database connection without encryption, it refuses to start. Better a loud
crash than a quiet hole.

One container runs three things: Caddy at the front door, Gunicorn running
Django, and the worker doing the slow jobs. If any one dies, the whole container
restarts.

**HANDOFF, SAY:** So you found a charity. But who are **you**? Yosef.

---

# Part 2: Yosef. "Who are you, and who says so?"

## The puzzle (1 min)

**YOSEF, SAY:**
On MaaserMart a rabbi can endorse a charity. An owner can change its page. So
what happens if I sign up and announce, "I'm a rabbi, and I own that charity"?

Nothing. That's my whole part: you can claim anything, but a human has to say
yes.

**SHOW:** design.docx, Login and Signup.

**SAY:** The design asked for one login system with different dashboards, and a
signup that proves your email with a six-digit code.

## Sign up, live (4 min)

**DO:** open `/accounts/signup/`.

**SAY:** Three doors. "I want to give tzedaka." "I run a charity." "I am a
rabbi."

**DO:** pick **I am a rabbi**. Fill it in. Also tick "a member". Submit, take
the code from your email, and enter it.

**SAY:** No account exists until that code is right. It lasts 15 minutes and you
get five tries. Because I ticked "a member", I'm a member right away. "Rabbi" is
only an application.

**DO:** fill in the rabbi application. In the private window log in as admin,
open `/admin/approvals/`, and approve it. Refresh the rabbi's window.

**SAY:** Now there's a Rabbi dashboard. Approving gave exactly that one role.
Roles never bring other roles along.

**SHOW:** `/accounts/apply/` ("Add a role").

**SAY:** Already have an account? Add a role here.

**DO:** as the new rabbi, open a charity and add a haskama.

**SAY:** And there's our endorsement. One per rabbi per charity.

## Adding and editing a charity (3 min)

**DO:** open `/charity/add/` and request a new charity with a name close to an
existing one.

**SAY:** It warns me that something similar is already there, so we don't get
five copies. I can still insist.

**DO:** search the public list: not there. Approve it as admin. Search again:
there.

**SAY:** Born hidden, published by approval. Even a visitor with no account can
suggest one.

**DO:** as your owner, edit a charity's tagline. Show it hasn't changed yet. Then
approve it as admin.

**SAY:** Owners propose, admins decide. Each changed field is its own request,
so one bad change doesn't sink the good ones. Send a newer change to the same
field and it replaces the waiting one.

## Inside an approval (3 min)

**SHOW:** `apps/approvals/models.py`, `ApprovalRequest`.

**YOSEF, SAY:**
Start at the center: one row. Who asked, what kind, pending or approved or
rejected, who decided, and when. Four kinds: rabbi, owner claim, new charity,
edit. We keep rejected ones, so there's a trail. And "pending" lives here only,
not copied onto the charity. One fact, one home.

**SHOW:** `apps/approvals/services.py`, `decide_request`.

**SAY:** One ring out: deciding. Two admins click at the same instant. What
happens? The row is locked. The second one waits, then is told it's already
decided. The decision and its effect, publish the charity or grant the role, are
saved together or not at all. The email goes out only **after** the save, so we
never email good news that didn't happen.

You also can't become the owner of a charity that isn't published yet. Approve
the charity first.

**SHOW:** `views.py` and the queue page.

**SAY:** And outside, the queue: oldest first, grouped by signup. Not an admin?
You get "page not found". We don't even admit the page is there.

## Logging in (2 min)

**SHOW:** `apps/accounts/login.py`, `attempt_login`.

**YOSEF, SAY:**
Try guessing my password. Five wrong tries and the account locks for an hour.
Each try is counted **before** the password is checked, so firing many at once
doesn't sneak past. There's also a speed limit per network address, and a
password reset for the rest of us who forget.

**SHOW:** `routing.py`.

**SAY:** After login, one role goes straight to its dashboard. Several roles get
to choose.

## Dashboards and navigation (1 min) **[CUT FOR 30]**

**DO:** show the owner dashboard as your owner, and the admin dashboard.

**SAY:** Owners see how their charity is doing. Admins see what's waiting,
including a badge for unanswered tickets. The nav bar is built for whoever is
looking, so you aren't shown doors you can't open.

## Railway (1 min)

**SHOW:** `Dockerfile`, `predeploy.sh`, `.env.example`.

**YOSEF, SAY:**
We host on Railway. Before a new version takes traffic, it wakes the database if
it's asleep and applies database changes. Secrets live in environment variables,
never in the code. `.env.example` lists the names, not the secrets.

**HANDOFF, SAY:** Now you're signed in and clicking around. Benjamin remembers
everything you did. Politely.

---

# Part 3: Benjamin. "What did I just do?"

## The idea (1 min)

**BENJAMIN, SAY:**
My part is what happens after you look: your opinion, your history, and what we
suggest next.

**SHOW:** design.docx, Member History and Recommendations.

**SAY:** The design drew a dashboard with history on one side and
recommendations on the other, and an X on everything. You're in charge of what
you see.

## A brand new member (5 min)

**DO:** sign up as a new member (the code comes by email). Open
`/dashboard/member/`.

**SAY:** Empty. We know nothing about you, and we don't pretend to.

**DO:** open Tomchei Shabbos of Lakewood three times. Return to the dashboard.

**SAY:** Three visits. Now there's history, and suggestions: that charity, and
others sharing its cause or location. That's Shaul's rules at work.

**DO:** click X on one recommendation.

**SAY:** Gone for good.

**DO:** click X on one history row, then **Clear all**.

**SAY:** Gone from your view.

**DO:** go back to the charity and write a review. Then edit it. Show the
average on the list.

**SAY:** One review per person per charity. Writing again edits it; you can't
vote twice. Only members can review.

**DO:** show the maaser line on the dashboard.

**SAY:** And a gentle reminder of what you still owe.

## Reviews, inside out (3 min)

**SHOW:** `apps/charities/models.py`, `Review`.

**BENJAMIN, SAY:**
The middle: charity, author, rating, text. Two rules sit in the database itself.
The rating is one to five. And one review per author per charity. Even a bug in
our own code couldn't break those.

**SHOW:** `forms.py`, then `services/page.py`, `save_review`.

**SAY:** Around that, the form checks what you typed, and the service either
creates your review or updates the one you have.

## History: hide, don't delete (3 min)

**SHOW:** `apps/events/models.py`, `Event`.

**BENJAMIN, SAY:**
Every view and link click is one small event: who, which charity, what, when.
Guests count too, just with no name. And one flag: `hidden_by_user`.

"Clear all" doesn't delete anything. It raises that flag. Your list is empty,
but the charity's totals stay true.

**SHOW:** `apps/events/repositories.py`, then `services.py`.

**SAY:** Same rings as before: the repository asks the database, and the service
is the door. The dashboard knocks on that door.

Here's the clever bit. In recommendations, a hidden visit still counts in your
total, but not toward that charity. Otherwise hiding one thing would make
everything else look more popular with you.

**SHOW:** `apps/dashboards/views/member.py`.

**SAY:** On the outside: you must be a logged-in member, and you can only touch
your own history and your own suggestions.

## AWS (2 min)

**SHOW:** D-081 in `docs/DECISIONS.md`. Do not open the AWS console on camera
unless account details are hidden.

**BENJAMIN, SAY:**
The course said: use AWS. We use three services, in Ohio.

**RDS** is our PostgreSQL database: small, encrypted, backed up, and reachable
only from approved addresses. **SQS** is the queue, a to-do list for the worker.
A job that keeps failing is set aside after five tries, not lost. **SES** sends
our email from maasermart.com.

And the money trick: the database is **stopped when nobody's using the site**.
The first visitor waits while it wakes up. A student budget has opinions.

## Proof it works (1 min) **[CUT FOR 30]**

**SHOW:** `tests/unit/test_reviews.py`, `test_member_history.py` and
`tests/integration/test_member_dashboard.py`.

**BENJAMIN, SAY:** We don't just click around and hope. These tests cover
reviews, history and the member dashboard, and they run on every pull request.

---

# Closing (1 min)

**SHAUL, SAY:** So: you find a charity,

**YOSEF:** you prove who you are before you get to speak for one,

**BENJAMIN:** and what you do shapes what you see next.

**SHAUL:** One program, nine rooms, three students. Now go give your maaser.

**BENJAMIN:** (looking at the maaser page) You still owe sixty dollars.

---

# Backup material

**If the video runs short:** show `docs/CODEBASE-MAP.md`, run `uv run pytest`,
or try more filters and sort orders.

**If something fails live:**

- Waiting page: the site was asleep. Leave it; it reloads by itself.
- No signup code: check spam. **Resend** is on the code page.
- No recommendations: use a brand new member, not an old account.
- Chatbot doesn't answer: skip it and say what it does.
- A page is in a strange state: retake from the last heading.

## Likely questions

**Why a monolith?** Three people and one small budget. One thing to run, and the
`services.py` doors keep it from turning into spaghetti.

**Why a repository layer on top of Django's ORM?** So database queries live in
one place and the services don't care how they're written.

**Why not use Django's admin for approvals?** Approving does several things at
once and emails someone. That needs our own rules. Django's admin is still there
at `/django-admin/`.

**What about privacy?** You can hide your history, and the chatbot's log records
counts, never what you typed.

**What happens when the database is asleep?** The app starts it, and the visitor
sees a waiting page that retries by itself.
