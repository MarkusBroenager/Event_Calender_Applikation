# Begivenhedskalender

En begivenhedskalender med et Flask-API og en Streamlit-frontend.
Man kan se seks begivenheder, oprette en konto, logge ind og gemme de
begivenheder, man gerne vil huske, i sin egen kalender. Pointen er at kunne finde en samlet oversigt af begivenheder verden over, for at få deres informationer på sit eget sprog og i sin egen tidszone. Den løser et personligt problem jeg har med at konstant at skulle oversætte tidspunkt til dansk tid (CET) for online begivenheder jeg er interesseret i. Mere bredt kunne den bruges til at finde spændende lokale begivenheder når man er ude og rejse.

## Sådan hænger det sammen

```
Streamlit (app.py)  ->  Flask (api.py)  ->  Firebase
```

Frontenden taler kun med API'et, og API'et er det eneste, der taler med
Firebase.

| Fil | Hvad den gør |
| --- | --- |
| `api.py` | Flask-API'et. Firebase Auth, bogmærkerne og ruterne |
| `begivenheder.py` | De seks begivenheder, som `api.py` importerer |
| `firebase.py` | Projekt-id og web-nøgle. Begge offentlige |
| `app.py` | Forsiden: log ind, opret konto og listen over begivenheder |
| `faelles.py` | `kald()` og sidebaren, som de tre Streamlit-filer deler |
| `pages/1_Begivenhed.py` | Detaljerne om én begivenhed |
| `pages/2_Kalender.py` | Ugekalender over det, man selv har gemt |
| `swagger.json` | Beskrivelsen af API'et i OpenAPI-format |

Streamlit lægger selv alt i `pages/` ind i menuen til venstre. Fordi hver
side køres for sig, ville `kald()` ellers skulle stå tre gange -- derfor
`faelles.py`.

## Hvad Firebase står for

Firebase klarer alt det med brugere, så der er ingen kodeord i koden:

- **Firebase Auth** opretter brugere og logger dem ind. API'et sender
  e-mail og kodeord videre til Firebase og får et id-token tilbage.
  Firebase bestemmer også reglerne, for eksempel at et kodeord skal være
  mindst seks tegn, og at den samme e-mail ikke kan bruges to gange.
- **Firestore** gemmer bogmærkerne i `bogmaerker/{uid}` som en liste af
  id'er.

## Ingen administratornøgle

API'et bruger ikke Firebases Admin-SDK. Det sender brugerens eget id-token
videre til Firestores REST-API, og **sikkerhedsreglerne** inde i Firebase
afgør, hvad der må lade sig gøre. Reglerne står ikke i koden -- de hører
til projektet hos Firebase -- men de ser sådan ud:

```
rules_version = '2';

service cloud.firestore {
  match /databases/{database}/documents {

    match /bogmaerker/{uid} {
      allow read, write: if request.auth != null && request.auth.uid == uid;
    }

    match /{document=**} {
      allow read, write: if false;
    }
  }
}
```

Det er den samme opbygning som en web- eller React Native-app(hvorfra jeg har fået inspiration til database), der taler
direkte med Firebase. De to værdier i `firebase.py` -- projekt-id og
web-nøgle -- er offentlige og må gerne ligge i repoet. De identificerer
bare projektet og giver ingen adgang i sig selv.

Derfor kan **andre klone projektet og køre det** uden at få noget
hemmeligt udleveret. De kan enten bruge projektet, som `firebase.py`
peger på, eller skifte til deres eget.

## Hvorfor begivenhederne ikke ligger i Firebase

Begivenhederne ligger som en liste i `begivenheder.py`, som `api.py`
importerer. Det er et bevidst valg.

En database giver mening for data, der ændrer sig. Det gør bogmærkerne, og
de ligger derfor i Firestore. Begivenhederne laves derimod ikke om, mens
programmet kører, og så er en liste i en fil både hurtigere at slå op i og
umulig at miste forbindelsen til.

En mulig udvidelse til applikationen ville være at rykke begivenhederne op i en database, ligesom firebase. Man ville så kunne skrubbe internettet for begivenheder med en agent, og lægge dem derind løbende. Det ville selvfølgelig komme med sin egne udfordringer og kræve en del kodeændringer. Den nuværende implementering var mest realistisk at opnå inden for opgavens tidsramme.

## Tiderne

Hver begivenhed står med den tid, der gælder dér hvor den foregår, og med
sin egen tidszone -- `Asia/Tokyo`, `Europe/London` og så videre. API'et
lægger tidszonen på og regner om til dansk tid med `zoneinfo`, før
begivenheden sendes videre. Frontenden regner altså aldrig selv på tid.

Det betyder også, at sommertid klarer sig selv. Lyskunst-udstillingen i
New York starter klokken 16 den 14. marts 2027, hvilket er samme dag som
USA skifter til sommertid -- og den vises rigtigt som 21:00 dansk tid.

Begivenhederne har to slags inddeling: `kategori` siger hvad det er
(koncert, festival, konvention ...), og `type` siger om man møder op, ser
med online, eller begge dele.

Id-tokenet fra Firebase holder kun en time. Derfor giver login også et
*fornyelses-token*, og `kald()` i `faelles.py` bruger det automatisk til
at hente et nyt, hvis API'en svarer 401. Man bliver altså ikke logget ud
midt i det hele.

## Kom i gang

Der skal ikke sættes noget op. De to værdier, appen har brug for, står i
`firebase.py`, og de er offentlige.

Start API'et i den ene terminal:

```powershell
uv run python api.py
```

Og frontenden i den anden:

```powershell
uv run streamlit run app.py
```

Frontenden ligger på <http://127.0.0.1:8501> og API'et på port 5000.
Første gang skal du oprette en konto under fanen "Opret konto".

### Med Docker

```powershell
docker compose up --build
```

Samme adresser. Der skal heller ikke her sættes miljøvariabler -- de to
containere henter selv værdierne fra `firebase.py`, og frontenden får
API'ets adresse gennem `API_URL` i `docker-compose.yml`.

### Et andet Firebase-projekt

Vil du køre mod dit eget, skal du bruge tre ting:

1. Et projekt med **Firestore** oprettet.
2. **Email/Password** slået til under Authentication -> Sign-in method.
3. **Reglerne ovenfor** indsat under Firestore Database -> Rules.

Skriv så projekt-id og web-API-nøglen ind i `firebase.py`. Begge står
under Project settings -> General. Web-nøglen dukker først op, når
projektet har en web-app registreret under "Your apps".

## Ruterne

Hele API'et er beskrevet i `swagger.json`. Filen kan åbnes i en
OpenAPI-fremviser, hvis man vil klikke sig igennem ruterne.

| Rute | Hvad den gør |
| --- | --- |
| `GET /begivenheder` | Alle seks. `?kategori=koncert` viser kun én slags |
| `GET /begivenheder/<id>` | Én begivenhed, eller 404 |
| `POST /auth/registrer` | Opretter en bruger i Firebase og giver et token |
| `POST /auth/login` | Logger ind i Firebase og giver et token |
| `GET /bogmaerker` | Id'erne på det, man har gemt |
| `PUT /bogmaerker/<id>` | Gemmer en begivenhed |
| `DELETE /bogmaerker/<id>` | Fjerner den igen |
| `POST /auth/forny` | Bytter fornyelses-tokenet til et nyt id-token |
| `GET /typer` | De tre typer: fysisk, hybrid, online |
| `GET /kategorier` | De seks kategorier |
| `GET /health` | Svarer API'en og Firebase? |

De tre `/bogmaerker`-ruter kræver `Authorization: Bearer <token>`.
API'et sender tokenet videre til Firestore, og afviser med 401, hvis
Firestore siger nej.

Firebase svarer på engelsk med koder som `WEAK_PASSWORD : Password should
be at least 6 characters`. Dem oversætter `paa_dansk()` i `api.py` til
noget, en bruger kan forstå, ud fra en lille tabel. Koder, der ikke står i
tabellen, kommer med råt i parentes, så de stadig kan slås op.

## Fejl og grænsetilfælde

| Situation | Hvad der sker |
| --- | --- |
| API'en kører ikke | "Kan ikke få forbindelse til API'en på ..." |
| API'en er for længe om det | Timeout efter 10 sekunder |
| Ukendt begivenheds-id | 404 med en besked |
| Ingen eller forkert token | 401, og knappen "Gem i kalender" er slået fra |
| E-mailen er i brug | "Den e-mail er allerede oprettet. Prøv at logge ind i stedet." |
| Kodeordet er for kort | "Dit kodeord skal være mindst seks tegn langt." |
| E-mailen er ikke en e-mail | "Det ser ikke ud som en rigtig e-mailadresse." |
| Forkert kodeord ved login | "Forkert e-mail eller kodeord." Der afsløres ikke hvilket af dem |
| Samme begivenhed gemt to gange | Id'et er der allerede, og der skrives ikke |
| Man åbner Begivenhed-siden direkte | "Vælg en begivenhed på forsiden først" |
| Ukendt rute eller forkert metode | 404 eller 405 som JSON, ikke en HTML-side |
| Ukendt kategori i `?kategori=` | 400 med listen over de gyldige |
| Ingen begivenheder i kategorien | "Der er ingen begivenheder i den kategori." Kan ikke ske med de seks, der er -- hver kategori har netop én |
| En gemt begivenhed i en anden uge | Vises under kalenderen med sin dato |
| Tokenet er udløbet | Fornyes automatisk, og kaldet prøves én gang til |
| Et token fra en anden bruger | Firestore afviser det, og API'et svarer 401 |
| Firebase svarer ikke | `GET /health` giver 503 med beskeden |

## Det jeg ville udvide

- Streamlit gemmer tokenet i `session_state`, som ryger, hvis man
  genindlæser siden i browseren.
- "Log ud" rydder kun browseren. Firebase-tokenet virker, indtil det
  udløber af sig selv efter en time. At lukke det ned med det samme
  kræver `revokeRefreshTokens`, som kun findes i Admin-SDK'en -- og den
  ville kræve en hemmelig nøgle, som ingen andre kunne få udleveret.
- Bogmærkerne læses og skrives igen. Har man to faner åbne, kan den ene
  overskrive den anden. En Firestore-transaktion ville løse det.
- Begivenhederne står kun på dansk. Skulle de kunne vises på flere
  sprog, kunne hver begivenhed have en `tekster`-blok med én indgang pr.
  sprog, og API'et kunne vælge dansk med engelsk som reserve. Så kunne
  man også søge på tværs af sprogene.
- Der er ingen fritekstsøgning. Man kan filtrere på kategori, men ikke
  lede efter et ord i titlen eller beskrivelsen.
- Begivenhederne kan kun laves om ved at rette i `begivenheder.py` og
  genstarte. Skulle de kunne oprettes undervejs, hørte de hjemme i
  Firestore -- se [Hvorfor begivenhederne ikke ligger i
  Firebase](#hvorfor-begivenhederne-ikke-ligger-i-firebase).
