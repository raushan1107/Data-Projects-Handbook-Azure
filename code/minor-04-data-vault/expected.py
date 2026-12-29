"""
expected.py - the answer sheet: what EACH demo user should see, worked out in plain Python.

Run:  python expected.py
Then compare with the app (tab 1). If the database shows something different,
a mask, a grant or a predicate is wrong.
"""

import vault_data as vd

MASKED_ALWAYS = ("date_of_birth", "pan_number", "current_ctc_lpa", "expected_ctc_lpa")   # only UNMASK-all sees these
RECRUITER_UNMASKED = ("full_name", "email", "phone")


def mask(column: str, value):
    """The same masks as schema.sql, done by hand."""
    if column == "full_name":                       # partial(1,"xxxxx",0)
        return value[:1] + "xxxxx"
    if column == "email":                           # email()
        return value[:1] + "XXX@XXXX.com"
    if column == "phone":                           # partial(0,"XXXXXX",4)
        return "XXXXXX" + value[-4:]
    if column == "pan_number":                      # partial(2,"XXXXXXX",1)
        return value[:2] + "XXXXXXX" + value[-1:]
    if column == "date_of_birth":                   # default() on a date
        return "1900-01-01"
    if column in ("current_ctc_lpa", "expected_ctc_lpa"):   # default() on a number
        return 0.0
    return value


COLUMNS = ["candidate_id", "full_name", "email", "phone", "date_of_birth", "city", "pan_number",
           "current_ctc_lpa", "expected_ctc_lpa"]


def visible_applications(user: str) -> list[tuple]:
    role = vd.DEMO_USERS[user]
    apps = [(i, *row) for i, row in enumerate(vd.APPLICATIONS, 1001)]
    if role == "recruiter":
        mine = {c for u, c in vd.RECRUITER_COMPANIES if u == user}
        apps = [a for a in apps if a[2] in mine]
    return apps


def visible_candidates(user: str) -> list[dict]:
    role = vd.DEMO_USERS[user]
    ids = {a[1] for a in visible_applications(user)} if role == "recruiter" else {c[0] for c in vd.CANDIDATES}
    rows = []
    for cand in vd.CANDIDATES:
        if cand[0] not in ids:
            continue
        row = dict(zip(COLUMNS, cand))
        if role == "analyst":
            row = {k: mask(k, v) for k, v in row.items()}
        elif role == "recruiter":
            row = {k: (v if k in RECRUITER_UNMASKED else mask(k, v)) for k, v in row.items()}
        rows.append(row)
    return rows


if __name__ == "__main__":
    for user, role in vd.DEMO_USERS.items():
        cands, apps = visible_candidates(user), visible_applications(user)
        print(f"\n{user} ({role}): {len(cands)} candidates, {len(apps)} applications "
              f"(ids {', '.join(str(a[0]) for a in apps)})")
        for row in cands[:2]:
            print("   ", " | ".join(str(row[c]) for c in COLUMNS))
