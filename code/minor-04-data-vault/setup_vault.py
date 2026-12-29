"""
setup_vault.py - build the careers_vault: tables with masks, fictional data, roles,
row-level security and sensitivity labels.

Run once, as the server's Entra admin (az login):   python setup_vault.py
Safe to run again, but it resets the data (schema.sql recreates the tables).
"""

from contextlib import closing

import expected
import vault

SCRIPTS = ["schema.sql", "seed.sql", "security.sql", "classify.sql"]

try:
    with closing(vault.connect()) as conn:
        for script in SCRIPTS:
            print(f"Running {script}: {vault.run_script(conn, script)} batch(es)")

        # Prove it straight away: count what each demo user can see, and compare with the answer sheet
        print(f"\n{'user':<12}{'candidates':>11}{'applications':>14}")
        all_ok = True
        for user in vault.DEMO_USERS:
            _, c = vault.run_as(conn, user, "SELECT COUNT(*) FROM dbo.candidates")
            _, a = vault.run_as(conn, user, "SELECT COUNT(*) FROM dbo.applications")
            want = (len(expected.visible_candidates(user)), len(expected.visible_applications(user)))
            ok = (c[0][0], a[0][0]) == want
            all_ok &= ok
            print(f"{user:<12}{c[0][0]:>11}{a[0][0]:>14}" + ("   ✓" if ok else f"   ✗ expected {want}"))
    print("\nThe vault is ready. ✅" if all_ok else "\nSomething differs: check security.sql. ❌")
except Exception as exc:
    raise SystemExit(f"❌ {vault.friendly_error(exc)}")
