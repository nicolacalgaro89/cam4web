# cam4web

Una webcam a scatti: un agente Raspberry invia JPEG tramite HTTPS a FastAPI; una pagina pubblica mostra l'ultima immagine e fino a 24 scatti orari. Nessun account utente richiesto. Python 3.10+ (Docker: 3.12).

## Prova locale senza Raspberry

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt
cp .env.example .env
# Sostituire il token in .env con un segreto casuale:
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
set -a
source .env
set +a
.venv/bin/python -m server.run
```

Aprire http://localhost:8000. In un secondo terminale, dalla cartella del repository:

```bash
export CAM4WEB_TOKEN='il-token-impostato-in-.env'
.venv/bin/python scripts/demo.py --hours 24 --output /tmp/cam4web-test.jpg
```

Il simulatore genera paesaggi geometrici esplicitamente marcati DEMO e invia 24 immagini con date nell'ultima giornata tramite le API reali. Per aggiornamenti continui con l'agente:

```bash
export CAM4WEB_URL=http://127.0.0.1:8000
export CAM4WEB_CAMERA=casa
export CAM4WEB_INTERVAL=60
.venv/bin/python agent/cam4web_agent.py --image /tmp/cam4web-test.jpg
# Aggiungere --once per un unico invio.
```

La modalità demo non è esposta dal server: richiede il token di caricamento. Lo storico si popola solo nelle ore ricevute; nessun dato viene inventato dal server. Per svuotare le prove, fermare il server ed eliminare la cartella locale `data/`.

## Deploy Railway da GitHub

1. Caricare questi file nel repository GitHub e collegarlo a un nuovo servizio Railway. Il Dockerfile alla radice viene usato da `railway.toml`.
2. Collegare un volume persistente al servizio, mount path `/data`.
3. Impostare `CAMERA_TOKENS` come JSON, ad esempio `{"casa":"SEGRETO-CASUALE-DI-ALMENO-24-CARATTERI"}`. Nell'interfaccia Railway inserire il JSON senza apici esterni. `DATA_DIR=/data` è già definito nell'immagine Docker.
4. Generare il dominio pubblico HTTPS. L'applicazione ascolta su `0.0.0.0:$PORT`; healthcheck `/health`.
5. Provare da locale: `CAM4WEB_TOKEN='segreto' .venv/bin/python scripts/demo.py --url https://nome.up.railway.app --hours 24`.
6. Configurare poi il Raspberry con lo stesso URL, camera e token.

Usare **una replica**: SQLite e il volume sono locali al servizio. Il volume non sostituisce un backup; Railway può avere una breve interruzione durante i deploy con volume. Il filesystem senza volume è effimero. Non vengono creati automaticamente servizio, volume o variabili sull'account Railway.

Riferimenti: [volumi Railway](https://docs.railway.com/volumes), [healthcheck](https://docs.railway.com/deployments/healthchecks), [configurazione](https://docs.railway.com/config-as-code/reference).

## Installazione sul Raspberry Pi 3B

Usare Raspberry Pi OS con stack camera moderno. Verificare prima l'acquisizione:

```bash
sudo apt update
sudo apt install rpicam-apps-lite
rpicam-still --nopreview --timeout 2000 --output /tmp/test.jpg
```

Su installazioni precedenti l'agente riconosce anche `libcamera-still`. Lo stack legacy `raspistill` non è supportato. [Documentazione camera Raspberry Pi](https://www.raspberrypi.com/documentation/computers/camera_software.html).

Copiare il repository in `/opt/cam4web`, quindi:

```bash
sudo useradd --system --no-create-home --groups video,render cam4web
sudo cp /opt/cam4web/agent/agent.env.example /etc/cam4web-agent.env
sudo chmod 600 /etc/cam4web-agent.env
sudo nano /etc/cam4web-agent.env
sudo cp /opt/cam4web/agent/cam4web-agent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cam4web-agent
sudo journalctl -u cam4web-agent -f
```

Impostare URL HTTPS, token, ID camera e intervallo nell'env. Il file deve essere leggibile da root: systemd passa le variabili al processo. Assicurarsi che script e cartelle in `/opt/cam4web` siano leggibili dall'utente `cam4web`. I gruppi `video` e `render` devono esistere sul sistema. Per applicare modifiche: `sudo systemctl restart cam4web-agent`.

L'agente, con filtro colore disattivato, usa solo la libreria standard Python e acquisisce JPEG 1280×720 di default. Prima dell'invio salva su microSD il primo scatto per ogni ora UTC: massimo 24 campioni, con scadenza dopo 24 ore. Se la rete manca, continua ad acquisire all'intervallo configurato; i timeout di acquisizione/invio possono allungare un ciclo. Gli scatti intermedi non vengono conservati.

Quando torna la rete, invia prima la foto corrente e poi fino a quattro campioni arretrati per ciclo, dal più vecchio. Una foto viene rimossa dalla coda solo dopo risposta positiva del server. Se l'invio si interrompe, riprende al ciclo successivo; la coda sopravvive al riavvio del processo o del Raspberry. Un'interruzione tra risposta del server e conferma locale può causare un reinvio; il server conserva comunque un solo campione per ora. I campioni già scaduti vengono eliminati senza invio. Non può recuperare immagini perse prima dell'installazione di questa versione, durante lo spegnimento del Raspberry o in caso di errore della camera.

Con systemd la coda è in `/var/lib/cam4web`, directory creata automaticamente e scrivibile dall'utente del servizio anche con `ProtectSystem=strict`. Avviando lo script manualmente usa `./agent-data`; `CAM4WEB_QUEUE_DIR` permette di cambiare percorso. La coda è separata per URL server e ID camera: cambiandoli, gli arretrati precedenti non vengono inviati alla nuova destinazione. SQLite riutilizza lo spazio liberato; la dimensione del file non si riduce necessariamente dopo l'invio.

Per aggiornare un Raspberry già installato, dopo aver pubblicato il codice su GitHub:

```bash
sudo systemctl stop cam4web-agent
sudo git -C /opt/cam4web pull --ff-only
sudo cp /opt/cam4web/agent/cam4web-agent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start cam4web-agent
sudo journalctl -u cam4web-agent -f
```

Non occorre modificare il token o reinstallare dipendenze. Nei log `Current image uploaded` indica lo scatto corrente e `Hourly image recovered` un campione recuperato dalla coda. Camera e permessi hardware restano da verificare sul dispositivo reale.

## Filtro software opzionale per camere NoIR

La NoIR vede anche infrarossi; di notte serve comunque luce, eventualmente da un illuminatore IR. In luce diurna la vegetazione può apparire magenta. Il filtro software attenua selettivamente viola/rosa, lasciando invariati gli altri colori prima della ricodifica JPEG. Non recupera il verde originale e modifica anche oggetti realmente viola/rosa. Il risultato è una vegetazione più neutra, tendente al grigio. Nessun servizio AI o NumPy: usa Pillow con operazioni vettoriali sull'immagine. Nella prova sul Raspberry del progetto, a 1280×720 la mediana di cinque elaborazioni è stata circa 237 ms, includendo lettura e ricodifica JPEG (Pillow 13, intensità 0.85); il tempo dipende da hardware, immagine e versione della libreria.

Per confrontare intensità diverse su una foto, senza modificare il servizio né inviare immagini:

```bash
# Sul Raspberry, se Pillow non è installato:
sudo apt install python3-pil
python3 /opt/cam4web/scripts/preview_filter.py /tmp/prova-colori.jpg \
  --output-dir /tmp/cam4web-filter-preview
```

La cartella contiene `comparison.jpg` e i singoli risultati con riduzione 0%, 50%, 85% e 100%. Per la prova locale usare `.venv/bin/python scripts/preview_filter.py ...`.

Per attivare il filtro nell'agente, dopo aver aggiornato il codice, aggiungere a `/etc/cam4web-agent.env`:

```ini
CAM4WEB_MAGENTA_REDUCTION=0.85
```

In alternativa, da una copia aggiornata del progetto fuori da `/opt/cam4web`, `sudo bash scripts/install_pi_filter.sh` installa Pillow se necessario, verifica il filtro, salva un backup in `/var/backups`, aggiorna i due file dell'agente e riavvia il servizio. Questo installer abilita il valore `0.85` tramite `/etc/cam4web-filter.env`, caricato dopo il file principale da un override systemd. Se si usa l'installer, modificare quel file per regolare il filtro o disattivarlo: ha precedenza su `/etc/cam4web-agent.env`.

Riavviare con `sudo systemctl restart cam4web-agent`. Il valore deve essere tra `0` (disattivato, nessuna dipendenza aggiuntiva o ricodifica) e `1` (massima attenuazione). Il filtro opera sui nuovi scatti, prima del salvataggio nella coda offline e dell'invio; gli arretrati esistenti restano come acquisiti. Non modifica automaticamente i parametri di acquisizione o la modalità notte. Per disattivarlo impostare `0` e riavviare. Serve il nuovo file `agent/color_filter.py` accanto allo script dell'agente.

## Contratto API

Documentazione interattiva `/docs`. Caricamento:

```bash
curl --fail-with-body -X POST "$CAM4WEB_URL/api/v1/cameras/casa/images" \
  -H "Authorization: Bearer $CAM4WEB_TOKEN" \
  -H 'Content-Type: image/jpeg' \
  -H "X-Captured-At: $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --data-binary @/tmp/cam4web-test.jpg
```

- `GET /api/v1/cameras`: ID delle camere pubbliche, senza token.
- `GET /api/v1/cameras/{id}/status`: metadati dell'ultima immagine, oppure `latest: null`.
- `GET /api/v1/cameras/{id}/latest`: JPEG corrente, 404 se assente.
- `GET /api/v1/cameras/{id}/history`: metadati dei campioni orari, dal più recente.
- `GET /api/v1/cameras/{id}/images/{image_id}`: JPEG; `?download=true` forza lo scaricamento (anche su `/latest`).

Letture pubbliche; scritture protette da token per camera. La dipendenza `can_view` concentra la politica di lettura in vista di account futuri; non vengono implementati account o ruoli fittizi. I token si ruotano aggiornando variabili server e agente. Non commetterli nel repository.

Accettati solo JPEG validi, massimo 5 MiB di upload e 20 milioni di pixel, data ISO 8601 con fuso nelle ultime 24 ore e tolleranza futura di 5 minuti. `MAX_IMAGE_BYTES` cambia il limite. Il server ricodifica in JPEG rimuovendo EXIF/GPS: il download non è l'originale byte per byte.

## Conservazione

SQLite contiene JPEG e metadati nella stessa transazione, sul volume. Il primo scatto **ricevuto** per ora UTC diventa il campione di quell'ora. Gli altri aggiornano l'immagine corrente solo se hanno data più recente; upload fuori ordine non riportano indietro la webcam. Si conservano al massimo 24 campioni orari più la corrente, eliminando quanto precede le ultime 24 ore. Gli estremi parziali delle ore sono limitati ai 24 campioni più recenti. Nessun riempimento per ore senza scatti.

Pulizia all'avvio, ogni minuto e durante gli upload; le API escludono immediatamente le immagini scadute. Gli scatti intermedi smettono di essere accessibili quando sostituiti. SQLite riutilizza lo spazio liberato; il file sul volume non necessariamente si riduce dopo le cancellazioni. L'interfaccia visualizza Europe/Rome, inclusi i cambi d'ora; lo stato “nessuno scatto recente” usa una soglia fissa di 3 minuti.

## Verifica

```bash
.venv/bin/python -m pytest -q
node --check server/static/app.js
```

`requirements.lock.txt` registra tutte le versioni usate nella verifica locale (Python 3.10); `requirements.txt` e `requirements-dev.txt` definiscono gli intervalli supportati.

I test verificano token, validazione, limiti, download, isolamento tra camere, scatti concorrenti, campionamento orario, arrivi fuori ordine, scadenza e persistenza alla riapertura, coda offline, recupero dopo riavvio e interruzione durante lo smaltimento. GitHub Actions li esegue su push e pull request.
