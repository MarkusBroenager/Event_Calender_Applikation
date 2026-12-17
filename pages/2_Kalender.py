from datetime import date, timedelta

import streamlit as st

from faelles import gemte_ider, kald, start_slut, vis_sidebar

UGEDAGE = ["Man", "Tir", "Ons", "Tor", "Fre", "Lør", "Søn"]

st.set_page_config(page_title="Kalender", page_icon=":calendar:", layout="wide")
st.title("Min kalender")
st.caption("Alle tidspunkter er vist i dansk tid")

vis_sidebar()

if "token" not in st.session_state:
    st.info("Log ind på forsiden for at se din kalender.")
    st.stop()

ok, begivenheder = kald("GET", "/begivenheder")

if not ok:
    st.stop()

gemte = gemte_ider()
mine = [b for b in begivenheder if b["id"] in gemte]

if not mine:
    st.info("Du har ikke gemt nogen begivenheder endnu.")
    st.stop()


# --- 1. Hvilken uge vises? ----------------------------------------------
def mandag_i(dag):
    return dag - timedelta(days=dag.weekday())


if "uge" not in st.session_state:
    st.session_state.uge = mandag_i(date.today())

kol_forrige, kol_idag, kol_naeste, _ = st.columns([2, 2, 2, 5])

if kol_forrige.button("← Forrige"):
    st.session_state.uge -= timedelta(days=7)

if kol_idag.button("I dag"):
    st.session_state.uge = mandag_i(date.today())

if kol_naeste.button("Næste →"):
    st.session_state.uge += timedelta(days=7)

mandag = st.session_state.uge
soendag = mandag + timedelta(days=6)

st.subheader(f"Uge {mandag.isocalendar().week} - {mandag:%d-%m-%Y} til {soendag:%d-%m-%Y}")


# --- 2. Begivenhederne lægges ud på deres dag ---------------------------
efter_dag = {}

for begivenhed in mine:
    start, slut = start_slut(begivenhed)
    efter_dag.setdefault(start.date(), []).append((start, slut, begivenhed))


# --- 3. Ugen tegnes som syv søjler --------------------------------------
for kolonne, nummer in zip(st.columns(7), range(7), strict=True):
    dag = mandag + timedelta(days=nummer)

    with kolonne:
        if dag == date.today():
            st.markdown(f"**{UGEDAGE[nummer]} {dag.day}. [i dag]**")
        else:
            st.markdown(f"**{UGEDAGE[nummer]} {dag.day}.**")

        for start, slut, begivenhed in sorted(efter_dag.get(dag, [])):
            st.caption(f"{start:%H:%M}-{slut:%H:%M}")
            st.markdown(f"**{begivenhed['titel']}**")

            if st.button("Åbn", key=f"dag_{begivenhed['id']}"):
                st.session_state.valgt = begivenhed["id"]
                st.switch_page("pages/1_Begivenhed.py")


# --- 4. Det der ligger uden for ugen ------------------------------------
udenfor = [b for b in mine if not mandag <= start_slut(b)[0].date() <= soendag]

if udenfor:
    st.divider()
    st.caption("Gemt, men i en anden uge:")
    for begivenhed in sorted(udenfor, key=lambda b: b["start"]):
        start, _ = start_slut(begivenhed)
        st.caption(f"{start:%d-%m-%Y} kl. {start:%H:%M} - {begivenhed['titel']}")
