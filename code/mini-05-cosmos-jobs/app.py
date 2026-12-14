"""
app.py - RR Skillverse Careers job board on Azure Cosmos DB for NoSQL.

Run:  streamlit run app.py
"""

import streamlit as st

import cosmos_store as cs

st.set_page_config(page_title="RR Skillverse Careers · Job Board", page_icon="💼", layout="wide")
st.title("💼 RR Skillverse Careers · Job Board")
st.caption("Mini project 5 · Azure Cosmos DB for NoSQL: documents, partition keys and request units")

try:
    settings = cs.get_settings()
    containers = cs.get_containers(settings)
except Exception as exc:
    st.error(cs.friendly_error(exc))
    st.stop()

if "ru_log" not in st.session_state:
    st.session_state.ru_log = []


def log(operation: str, ru: float, items: int) -> None:
    st.session_state.ru_log.append({"operation": operation, "items returned": items, "RU": ru})


jobs_c = containers[cs.JOBS]
t1, t2, t3, t4 = st.tabs(["1 · Documents", "2 · Three ways to read", "3 · Match and apply", "4 · RU meter"])

# --- 1. Documents --------------------------------------------------------------
with t1:
    st.markdown("Every job is a **JSON document**. Internships have a stipend, contracts a day rate, "
                "full-time jobs a salary range. No `ALTER TABLE` needed.")
    if st.button("Load the seed data", type="primary"):
        try:
            summary = cs.load_all(containers)
            for name, s in summary.items():
                st.success(f"{name}: {s['items']} items upserted for {s['total_ru']} RU")
                log(f"Upsert all {name}", s["total_ru"], s["items"])
        except Exception as exc:
            st.error(cs.friendly_error(exc))
    seed = cs.read_seed(cs.JOBS)
    left, right = st.columns(2)
    with left:
        pick = st.selectbox("Look at one job", [f"{j['id']} · {j['title']} · {j['city']}" for j in seed])
        st.json(next(j for j in seed if j["id"] == pick.split(" · ")[0]))
    with right:
        st.markdown("**Fields and how many documents have them**")
        st.dataframe(cs.field_report(seed), width="stretch", hide_index=True)

# --- 2. Reads ------------------------------------------------------------------
with t2:
    st.markdown("The container `jobs` is partitioned by **/city**. Compare the cost of three reads.")
    cities = sorted({j["city"] for j in cs.read_seed(cs.JOBS)})
    a, b, c = st.columns(3)
    with a:
        st.markdown("**① Point read** (id + city)")
        job_id = st.text_input("Job id", "J001")
        city = st.selectbox("City (partition key)", cities, index=cities.index("Remote"))
        if st.button("Read item"):
            try:
                item, ru = cs.point_read(jobs_c, job_id, city)
                log(f"Point read {job_id}", ru, 1 if item else 0)
                st.write(item or "Not found. Is the city right? The same id in another partition is another item.")
                st.metric("Cost", f"{ru} RU")
            except Exception as exc:
                st.error(cs.friendly_error(exc))
    with b:
        st.markdown("**② Query in one partition**")
        city2 = st.selectbox("City", cities, key="city2")
        skill = st.text_input("Skill", "SQL")
        if st.button("Query one city"):
            try:
                rows, ru = cs.jobs_in_city(jobs_c, city2, skill)
                log(f"Query {city2} for {skill}", ru, len(rows))
                st.dataframe(rows, width="stretch", hide_index=True)
                st.metric("Cost", f"{ru} RU")
            except Exception as exc:
                st.error(cs.friendly_error(exc))
    with c:
        st.markdown("**③ Cross-partition query**")
        skill3 = st.text_input("Skill ", "SQL", key="skill3")
        if st.button("Query every city"):
            try:
                rows, ru = cs.jobs_anywhere(jobs_c, skill3)
                log(f"Query all cities for {skill3}", ru, len(rows))
                st.dataframe(rows, width="stretch", hide_index=True)
                st.metric("Cost", f"{ru} RU")
            except Exception as exc:
                st.error(cs.friendly_error(exc))
    job_type = st.selectbox("Count jobs of type (an aggregate across partitions)",
                            ["full-time", "internship", "contract", "part-time"])
    if st.button("Count"):
        try:
            n, ru = cs.count_by_type(jobs_c, job_type)
            log(f"COUNT {job_type}", ru, 1)
            st.write(f"**{n}** {job_type} jobs · {ru} RU")
        except Exception as exc:
            st.error(cs.friendly_error(exc))

# --- 3. Match and apply ----------------------------------------------------------
with t3:
    profiles = {p["id"]: p for p in cs.read_seed(cs.PROFILES)}
    who = st.selectbox("Candidate", list(profiles), format_func=lambda p: f"{profiles[p]['name']} · {profiles[p]['headline']}")
    st.caption(f"Skills: {', '.join(profiles[who]['skills'])} · Cities: {', '.join(profiles[who]['preferred_cities'])} "
               f"· Looking for: {', '.join(profiles[who]['looking_for'])}")
    try:
        found, ru = cs.matches_for(containers, who)
        st.dataframe([{k: v for k, v in j.items() if k != "score"} for j in found], width="stretch", hide_index=True)
        st.caption(f"{len(found)} matching jobs · {ru} RU (profile point read + one cross-partition query)"
                   + ("" if found else " · Nothing yet? Load the seed data in tab 1."))
    except Exception as exc:
        found = []
        st.error(cs.friendly_error(exc))
    if found:
        target = st.selectbox("Apply for", [f"{j['id']} · {j['title']} · {j['city']}" for j in found])
        if st.button("Apply"):
            job_id, _, city = target.split(" · ")
            try:
                result = cs.apply(containers, who, job_id, city)
                log(f"Apply {who} → {job_id}", result["ru"], 2)
                if result["new_application"]:
                    st.success(f"Applied. Saved on the job and on the profile with ETag checks · {result['ru']} RU")
                else:
                    st.info(f"Already applied, nothing changed · {result['ru']} RU")
            except Exception as exc:
                st.error(cs.friendly_error(exc))

# --- 4. RU meter -------------------------------------------------------------------
with t4:
    st.markdown("Everything you did in this session, and what Cosmos DB charged for it. "
                "Free tier: the first **1000 RU/s** and **25 GB** of the account are free.")
    if st.session_state.ru_log:
        st.dataframe(st.session_state.ru_log, width="stretch", hide_index=True)
        st.metric("Total", f"{round(sum(r['RU'] for r in st.session_state.ru_log), 2)} RU")
    else:
        st.caption("Nothing yet. Try the reads in tab 2.")
