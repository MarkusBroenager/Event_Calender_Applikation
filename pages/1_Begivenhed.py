import streamlit as st

from faelles import gemte_ider, kald, start_slut, vis_sidebar

st.set_page_config(page_title="Begivenhed", page_icon=":calendar:")
vis_sidebar()

if "valgt" not in st.session_state:
    st.info("Vælg en begivenhed på forsiden først.")
    st.stop()

ok, begivenhed = kald("GET", f"/begivenheder/{st.session_state.valgt}")

if not ok:
    st.stop()

st.title(begivenhed["titel"])
st.write(begivenhed["beskrivelse"])

st.caption(
    f"{begivenhed['kategori'].capitalize()} - {begivenhed['type']} - kilde: {begivenhed['kilde']}"
)

start, slut = start_slut(begivenhed)

st.subheader("Hvornår")
st.write(f"{start:%d-%m-%Y} kl. {start:%H:%M}-{slut:%H:%M} dansk tid")

if begivenhed["tidszone"] != "Europe/Copenhagen":
    st.caption(f"Begivenheden foregår i {begivenhed['tidszone']} og er regnet om.")

st.subheader("Hvor")
if begivenhed["adresse"]:
    st.write(begivenhed["adresse"])
    st.write(f"{begivenhed['by']}, {begivenhed['land']}")
if begivenhed["stream_url"]:
    st.write(f"Stream: {begivenhed['stream_url']}")
if not begivenhed["adresse"] and not begivenhed["stream_url"]:
    st.write("Stedet er ikke oplyst.")

st.subheader("Pris")
st.write("Gratis" if begivenhed["gratis"] else "Koster penge")
if begivenhed["billet_url"]:
    st.write(f"Billetter: {begivenhed['billet_url']}")

st.divider()

if "token" not in st.session_state:
    st.caption("Log ind på forsiden for at gemme begivenheden.")

elif begivenhed["id"] in gemte_ider():
    if st.button("Fjern fra kalender"):
        ok, _ = kald("DELETE", f"/bogmaerker/{begivenhed['id']}")
        if ok:
            st.rerun()

elif st.button("Gem i kalender"):
    ok, _ = kald("PUT", f"/bogmaerker/{begivenhed['id']}")
    if ok:
        st.rerun()
