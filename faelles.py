import os
from datetime import datetime

import httpx
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:5000")

TIMEOUT = 10


def vis_statusfejl(fejl):
    try:
        besked = fejl.response.json().get("error", "Ukendt fejl")
    except ValueError:
        besked = fejl.response.text or "Ukendt fejl"
    st.error(besked)


def forny_token():
    if "fornyelse" not in st.session_state:
        return False

    try:
        svar = httpx.post(
            f"{API_URL}/auth/forny",
            json={"fornyelse": st.session_state.fornyelse},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError:
        return False

    if svar.status_code != 200:
        return False

    st.session_state.token = svar.json()["token"]
    st.session_state.fornyelse = svar.json()["fornyelse"]
    return True


def kald(metode, sti, foerste_forsoeg=True, **kw):
    token = st.session_state.get("token")
    hoveder = {"Authorization": f"Bearer {token}"} if token else {}

    try:
        with httpx.Client(base_url=API_URL, timeout=TIMEOUT) as klient:
            svar = klient.request(metode, sti, headers=hoveder, **kw)
            svar.raise_for_status()

            if svar.status_code == 204:
                return True, None
            return True, svar.json()

    except httpx.HTTPStatusError as fejl:
        if fejl.response.status_code == 401 and foerste_forsoeg and forny_token():
            return kald(metode, sti, foerste_forsoeg=False, **kw)
        vis_statusfejl(fejl)

    except (httpx.ConnectError, httpx.ConnectTimeout):
        st.error(f"Kan ikke få forbindelse til API'en på {API_URL}. Kører den?")

    except httpx.TimeoutException:
        st.error(f"API'en svarede ikke inden for {TIMEOUT} sekunder.")

    return False, None


def vis_sidebar():
    with st.sidebar:
        if "token" in st.session_state:
            st.caption(f"Logget ind som {st.session_state['email']}")
            if st.button("Log ud"):
                st.session_state.clear()
                st.rerun()
        else:
            st.caption("Ikke logget ind")

        st.divider()
        st.caption(f"API: {API_URL}")


def gemte_ider():
    if "token" not in st.session_state:
        return []

    ok, data = kald("GET", "/bogmaerker")
    return data["ider"] if ok else []


def start_slut(begivenhed):
    return (
        datetime.fromisoformat(begivenhed["start"]),
        datetime.fromisoformat(begivenhed["slut"]),
    )
