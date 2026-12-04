# Skydelis.lt · Home Assistant
Vienas integracijos įrašas susieja vieną galios jutiklį ir to paties įrenginio šiandienos veikimo trukmės jutiklį. Kitam įrenginiui pridėkite dar vieną įrašą. Siunčiama kas minutę. Nutrūkus ryšiui praleisti galios mėginiai neatkuriami. Dienos trukmę toliau skaičiuoja Home Assistant.

## Serveris
Esamame projekte įgyvendinkite POST /api/device-readings arba naudokite example_server/app.py vieniems namams. Pavyzdys naudoja Python 3.10+, FastAPI su Pydantic 2 ir SQLite. Iš example_server katalogo virtualioje aplinkoje:
```bash
python -m pip install fastapi 'pydantic>=2,<3' uvicorn
export SKYDELIS_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SKYDELIS_DB="$PWD/readings.sqlite3"
uvicorn app:app --host 127.0.0.1 --port 8765
```
Tą patį raktą išsaugokite slaptažodžių tvarkyklėje ir serverio paslaugos aplinkoje. Paleidžiant iš naujo naudokite jau išsaugotą raktą. Esamame HTTPS reverse proxy nukreipkite tik kelią /api/device-readings į 127.0.0.1:8765 tuo pačiu keliu ir perduokite Authorization antraštę. Keliems klientams naudokite atskirus paskyrų raktus ir duomenis susiekite su autentifikuota paskyra.

## Home Assistant
Settings → Devices & services → Helpers → Create helper. Jei neturite įrenginio veikimo būsenos, sukurkite Threshold pagal galios jutiklį su Upper limit tarp budėjimo ir darbinės galios. Sukurkite History Stats pagal veikimo būseną: State = on, Type = time, Start = {{ today_at() }}, End = {{ now() }}. Šiai funkcijai reikalinga įrašoma būsenos istorija.

## Diegimas
Vietiniam bandymui nukopijuokite custom_components/skydelis į HA konfigūracijos katalogą prie configuration.yaml išlaikydami struktūrą custom_components/skydelis. Paleiskite HA iš naujo. Per Settings → Devices & services → Add integration pasirinkite Skydelis.lt. Pasirinkite abu jutiklius ir įveskite serverio raktą.

HACS → ⋮ → Custom repositories pridėkite https://github.com/kubickasa/skydelis-home-assistant ir pasirinkite Integration. Suraskite Skydelis.lt, spauskite Download, paleiskite HA iš naujo ir pridėkite integraciją. Jei anksčiau įdiegėte rankiniu būdu, HACS turi valdyti tą patį katalogą.

## Patikra
Po 1–2 minučių serverio žurnale ieškokite POST /api/device-readings ir HTTP 204. SQLite patikra:
```sql
SELECT * FROM readings ORDER BY rowid DESC LIMIT 10;
```
device_id yra HA integracijos įrašo ID. Susiekite jį su svetainėje rodomu pavadinimu. recorded_at apima laiko juostos poslinkį. Neprieinamų jutiklių reikšmės yra null. Vienam įrenginiui rodykite naujausią dienos trukmės reikšmę. 401 reiškia, kad raktai nesutampa, 404 – tikrinkite API kelią.
