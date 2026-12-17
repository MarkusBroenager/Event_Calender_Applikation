import base64
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from flask import Flask, request

from begivenheder import KATEGORIER, TYPER, begivenheder
from firebase import PROJEKT_ID, WEB_NOEGLE

IDENTITY = os.environ.get("IDENTITY_URL", "https://identitytoolkit.googleapis.com/v1/accounts")
FORNYELSE = os.environ.get("TOKEN_URL", "https://securetoken.googleapis.com/v1/token")
FIRESTORE = os.environ.get(
    "FIRESTORE_URL",
    f"https://firestore.googleapis.com/v1/projects/{PROJEKT_ID}/databases/(default)/documents",
)

DANSK = ZoneInfo("Europe/Copenhagen")

app = Flask(__name__)


def i_dansk_tid(begivenhed):
    zone = ZoneInfo(begivenhed["tidszone"])

    def om(tekst):
        lokal = datetime.fromisoformat(tekst).replace(tzinfo=zone)
        return lokal.astimezone(DANSK).isoformat()

    return {**begivenhed, "start": om(begivenhed["start"]), "slut": om(begivenhed["slut"])}


def find_begivenhed(begivenhed_id):
    for begivenhed in begivenheder:
        if begivenhed["id"] == begivenhed_id:
            return begivenhed
    return None


FEJLBESKEDER = {
    "EMAIL_EXISTS": "Den e-mail er allerede oprettet. Prøv at logge ind i stedet.",
    "INVALID_EMAIL": "Det ser ikke ud som en rigtig e-mailadresse.",
    "MISSING_EMAIL": "Skriv en e-mailadresse.",
    "MISSING_PASSWORD": "Skriv et kodeord.",
    "WEAK_PASSWORD": "Dit kodeord skal være mindst seks tegn langt.",
    "INVALID_LOGIN_CREDENTIALS": "Forkert e-mail eller kodeord.",
    "INVALID_PASSWORD": "Forkert e-mail eller kodeord.",
    "EMAIL_NOT_FOUND": "Forkert e-mail eller kodeord.",
    "USER_DISABLED": "Kontoen er spærret.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "For mange forsøg. Vent lidt og prøv igen.",
    "OPERATION_NOT_ALLOWED": "Login med e-mail er ikke slået til i Firebase-projektet.",
}


def paa_dansk(kode):
    return FEJLBESKEDER.get(kode.split(" : ")[0].strip(), f"Firebase afviste det ({kode})")


def firebase_konto(handling, email, kodeord):
    svar = httpx.post(
        f"{IDENTITY}:{handling}",
        params={"key": WEB_NOEGLE},
        json={"email": email, "password": kodeord, "returnSecureToken": True},
        timeout=10,
    )

    if svar.status_code != 200:
        return None, paa_dansk(svar.json().get("error", {}).get("message", "UKENDT_FEJL"))

    return svar.json(), None


def logget_ind():
    token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()

    try:
        krop = token.split(".")[1]
        data = json.loads(base64.urlsafe_b64decode(krop + "=" * (-len(krop) % 4)))
        return token, data["user_id"]
    except Exception:
        return None, None


def bogmaerke_sti(uid):
    return f"{FIRESTORE}/bogmaerker/{uid}"


def hoved(token):
    return {"Authorization": f"Bearer {token}"}


def hent_ider(token, uid):
    svar = httpx.get(bogmaerke_sti(uid), headers=hoved(token), timeout=10)

    if svar.status_code == 404:
        return []

    svar.raise_for_status()
    felter = svar.json().get("fields", {})
    vaerdier = felter.get("ider", {}).get("arrayValue", {}).get("values", [])

    return sorted(int(v["integerValue"]) for v in vaerdier)


def skriv_ider(token, uid, ider):
    krop = {
        "fields": {
            "ider": {"arrayValue": {"values": [{"integerValue": str(i)} for i in sorted(ider)]}}
        }
    }
    httpx.patch(bogmaerke_sti(uid), headers=hoved(token), json=krop, timeout=10).raise_for_status()


def firestore_fejl(fejl):
    if fejl.response.status_code in (401, 403):
        return {"error": "Log ind først"}, 401

    return {"error": "Databasen svarede ikke som ventet"}, 502


@app.post("/auth/registrer")
def registrer():
    data = request.get_json(silent=True) or {}
    svar, fejl = firebase_konto("signUp", data.get("email", ""), data.get("kodeord", ""))

    if fejl:
        return {"error": fejl}, 400

    return {
        "token": svar["idToken"],
        "fornyelse": svar["refreshToken"],
        "email": svar["email"],
    }, 201


@app.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    svar, fejl = firebase_konto(
        "signInWithPassword", data.get("email", ""), data.get("kodeord", "")
    )

    if fejl:
        return {"error": fejl}, 401

    return {
        "token": svar["idToken"],
        "fornyelse": svar["refreshToken"],
        "email": svar["email"],
    }, 200


@app.get("/begivenheder")
def hent_begivenheder():
    kategori = request.args.get("kategori")

    if kategori and kategori not in KATEGORIER:
        return {"error": f"Ukendt kategori. Vælg en af: {', '.join(KATEGORIER)}"}, 400

    valgte = [b for b in begivenheder if not kategori or b["kategori"] == kategori]

    return [i_dansk_tid(b) for b in valgte], 200


@app.get("/begivenheder/<int:begivenhed_id>")
def hent_begivenhed(begivenhed_id):
    begivenhed = find_begivenhed(begivenhed_id)
    if begivenhed is None:
        return {"error": f"Begivenhed {begivenhed_id} findes ikke"}, 404
    return i_dansk_tid(begivenhed), 200


@app.get("/bogmaerker")
def hent_bogmaerker():
    token, uid = logget_ind()
    if uid is None:
        return {"error": "Log ind først"}, 401

    try:
        return {"ider": hent_ider(token, uid)}, 200
    except httpx.HTTPStatusError as fejl:
        return firestore_fejl(fejl)


@app.put("/bogmaerker/<int:begivenhed_id>")
def gem_bogmaerke(begivenhed_id):
    token, uid = logget_ind()
    if uid is None:
        return {"error": "Log ind først"}, 401

    if find_begivenhed(begivenhed_id) is None:
        return {"error": f"Begivenhed {begivenhed_id} findes ikke"}, 404

    try:
        ider = hent_ider(token, uid)

        if begivenhed_id not in ider:
            ider.append(begivenhed_id)
            skriv_ider(token, uid, ider)

        return {"ider": sorted(ider)}, 200
    except httpx.HTTPStatusError as fejl:
        return firestore_fejl(fejl)


@app.delete("/bogmaerker/<int:begivenhed_id>")
def slet_bogmaerke(begivenhed_id):
    token, uid = logget_ind()
    if uid is None:
        return {"error": "Log ind først"}, 401

    try:
        ider = hent_ider(token, uid)

        if begivenhed_id in ider:
            ider.remove(begivenhed_id)
            skriv_ider(token, uid, ider)

        return "", 204
    except httpx.HTTPStatusError as fejl:
        return firestore_fejl(fejl)


@app.post("/auth/forny")
def forny():
    data = request.get_json(silent=True) or {}

    svar = httpx.post(
        FORNYELSE,
        params={"key": WEB_NOEGLE},
        data={"grant_type": "refresh_token", "refresh_token": data.get("fornyelse", "")},
        timeout=10,
    )

    if svar.status_code != 200:
        return {"error": "Fornyelsen blev afvist. Log ind igen."}, 401

    return {
        "token": svar.json()["id_token"],
        "fornyelse": svar.json()["refresh_token"],
    }, 200


@app.get("/typer")
def hent_typer():
    return {"typer": list(TYPER)}, 200


@app.get("/kategorier")
def hent_kategorier():
    return {"kategorier": list(KATEGORIER)}, 200


@app.get("/health")
def health():
    try:
        httpx.get(f"{FIRESTORE}/bogmaerker", timeout=10)
    except httpx.HTTPError as fejl:
        return {"error": f"Firebase svarer ikke: {fejl}"}, 503

    return {"begivenheder": len(begivenheder), "projekt": PROJEKT_ID}, 200


@app.errorhandler(404)
def ikke_fundet(_):
    return {"error": "Ruten findes ikke"}, 404


@app.errorhandler(405)
def forkert_metode(_):
    return {"error": "Den metode kan ruten ikke"}, 405


@app.errorhandler(500)
def serverfejl(_):
    return {"error": "Der gik noget galt i API'en"}, 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
