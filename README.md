# Skydelis.lt · Home Assistant
Siunčia galios rodmenis ir veikimo laikotarpius į skydelis.lt. Vienam įrenginiui pakanka vieno galios jutiklio (W arba kW).

## Diegimas
HACS → Custom repositories → https://github.com/kubickasa/skydelis-home-assistant → Integration → Download. Paleiskite Home Assistant iš naujo. Settings → Devices & services → Add integration → Skydelis.lt. Pirmą kartą įrašykite skydelis.lt paskyros API raktą. Tuomet integracijos puslapyje spauskite Add entry (arba Add integration → Skydelis.lt) ir pasirinkite galios jutiklį bei veikimo ribą. Visi nauji įrenginiai naudos paskyros raktą. Raktui pakeisti paskyros įrašo meniu pasirinkite Reconfigure. Atnaujinus iš 0.2 su vienu esamu raktu, pirmas Add entry sukuria paskyros įrašą iš išsaugoto rakto. Dar kartą spauskite Add entry įrenginiui pridėti. Įrenginys veikia, kai galia viršija šią ribą. Kiekvienam papildomam įrenginiui pridėkite integracijos įrašą.

Esami 0.1 įrašai išsaugo įrenginio ID ir savo trukmės jutiklį. Jiems taikoma 5 W veikimo riba. Siuntimas vyksta kas minutę ir iškart pasikeitus veikimo būsenai. Vidutinė galia apskaičiuojama pagal laiką, energija integruojant paskutinę išmatuotą galią iki kito rodmens. Jei įrenginys jau veikė stebėjimo pradžioje, rodoma „Stebima nuo“. Perkrovus HA arba praradus jutiklį, ankstesnis laikotarpis pažymimas kaip nutrūkęs. Nepersiųsti įrašai saugomi lokaliai ir siunčiami iš eilės ryšiui atsikūrus.

## Serveris
Pirmiausia atnaujinkite imtuvą. Vieniems namams skirtas FastAPI pavyzdys naudoja SQLite ir esamus v0.1 readings duomenis. Virtualioje Python 3.10+ aplinkoje, example_server kataloge:
```bash
python -m pip install fastapi 'pydantic>=2,<3' uvicorn
# Pirmam paleidimui sugeneruokite raktą ir išsaugokite jį saugiai.
export SKYDELIS_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SKYDELIS_DB="$PWD/readings.sqlite3"
uvicorn app:app --host 127.0.0.1 --port 8765
```
Atnaujindami naudokite ankstesnį raktą ir duomenų bazės kelią. Per svetainės HTTPS reverse proxy nukreipkite /api/device-readings ir visus jo antrinius kelius į šį procesą, perduodami Authorization antraštę. Kelioms paskyroms raktus ir įrenginius susiekite su autentifikuotu savininku savo svetainės serveryje.

## Peržiūra
Atidarykite /api/device-readings/view, įveskite raktą ir pasirinkite įrenginį. Rodomi 100 naujausių veikimo laikotarpių ir iki 1440 paskutinių galios rodmenų. Mygtukas Atnaujinti iš naujo užklausia duomenų. Užklausos svetainės integracijai:
- POST /api/device-readings priima rodmenį, įvykio ID ir veikimo laikotarpio suvestinę. Pakartotinai gautas įvykis pagal ID įskaitomas vieną kartą.
- GET /api/device-readings/devices grąžina įrenginių ID.
- GET /api/device-readings/history?device_id=ID grąžina sessions ir points.

Kiekvienas naujas rodmuo taip pat perduoda `sensor_name` (Home Assistant rodomą pavadinimą) ir `entity_id` (pvz., `sensor.unas_power`). Svetainėje saugokite naujausią pavadinimą pagal paskyrą ir stabilų `device_id`. Pavyzdiniame imtuve GET /api/device-readings/device-labels grąžina įrenginius su pavadinimais.
