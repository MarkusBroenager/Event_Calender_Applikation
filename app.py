import streamlit as st

from faelles import gemte_ider, kald, start_slut, vis_sidebar

st.set_page_config(page_title="Begivenhedskalender", page_icon=":calendar:")
st.title("Begivenhedskalender")

if "besked" in st.session_state:
    st.success(st.session_state.pop("besked"))

vis_sidebar()


# --- 1. Log ind eller opret konto --------------------------------------
if "token" not in st.session_state:
    st.info("Log ind for at kunne gemme begivenheder i din kalender.")

    fane_ind, fane_ny = st.tabs(["Log ind", "Opret konto"])

    for fane, sti, knap in [
        (fane_ind, "/auth/login", "Log ind"),
        (fane_ny, "/auth/registrer", "Opret konto"),
    ]:
        with fane, st.form(sti):
            email = st.text_input("E-mail")
            kodeord = st.text_input("Kodeord", type="password")

            if st.form_submit_button(knap):
                ok, svar = kald("POST", sti, json={"email": email, "kodeord": kodeord})
                if ok:
                    st.session_state.token = svar["token"]
                    st.session_state.fornyelse = svar["fornyelse"]
                    st.session_state.email = svar["email"]
                    st.session_state.besked = f"Velkommen, {svar['email']}."
                    st.rerun()


# --- 2. Alle begivenheder ----------------------------------------------
st.divider()
st.subheader("Alle begivenheder")
st.caption("Alle tidspunkter er vist i dansk tid")

ok, kategorier = kald("GET", "/kategorier")
valgt = st.selectbox("Kategori", ["Alle"] + (kategorier["kategorier"] if ok else []))

sti = "/begivenheder" if valgt == "Alle" else f"/begivenheder?kategori={valgt}"
ok, begivenheder = kald("GET", sti)

if not ok:
    st.stop()

if not begivenheder:
    st.info("Der er ingen begivenheder i den kategori.")

gemte = gemte_ider()

for begivenhed in begivenheder:
    with st.container(border=True):
        start, slut = start_slut(begivenhed)

        st.markdown(f"**{begivenhed['titel']}**")
        st.caption(
            f"{begivenhed['kategori']} - {start:%d-%m-%Y} kl. {start:%H:%M}-{slut:%H:%M}"
            f" - {begivenhed['by'] or begivenhed['type']}"
            f" - {'gratis' if begivenhed['gratis'] else 'betaling'}"
        )

        kol_vis, kol_gem = st.columns(2)

        if kol_vis.button("Se detaljer", key=f"vis_{begivenhed['id']}"):
            st.session_state.valgt = begivenhed["id"]
            st.switch_page("pages/1_Begivenhed.py")

        if begivenhed["id"] in gemte:
            if kol_gem.button("Fjern fra kalender", key=f"fjern_{begivenhed['id']}"):
                ok, _ = kald("DELETE", f"/bogmaerker/{begivenhed['id']}")
                if ok:
                    st.rerun()

        elif kol_gem.button(
            "Gem i kalender",
            key=f"gem_{begivenhed['id']}",
            disabled="token" not in st.session_state,
        ):
            ok, _ = kald("PUT", f"/bogmaerker/{begivenhed['id']}")
            if ok:
                st.rerun()
