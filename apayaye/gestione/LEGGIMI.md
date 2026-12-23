# Apayaye — Gestione (minori, iscrizioni, attività, ore)

La parte **privata** dell'app Apayaye: anagrafica dei minori destinatari, iscrizioni e
consensi dei genitori, attività con le ore, ed **export nel formato del Ministero** (ReGiS).

È **una sola app** con il gioco, ma la gestione sta **dietro il login** e per **ruolo**:
il gioco resta pubblico, i dati dei minori no. Il gioco pubblico non tocca mai questo archivio.

## Ruoli
- **ufficio / admin** — tutto: anagrafica, iscrizioni, attività, ore, export.
- **operatore** (animatore/tutor) — segna presenze e ore delle **sue** attività; vede i minori iscritti all'attività scelta, e un altro solo cercandolo per cognome.
- **genitore** — sola lettura del **proprio** figlio (attività e ore).

## Cosa chiede il Ministero (template «Elenco minori destinatari», per ReGiS)
Per ogni minore: Cognome · Nome · **Codice fiscale** · Stato di nascita · Comune di nascita ·
Provincia · Genere · Data di nascita · CLP (2024-PE4-00024) · **Ore erogate** · **Ore previste** ·
Stato (Nuovo inserimento / Concluso / Rinunciatario).
Regole dure: età dal CF **11-17**, niente CF doppi o incoerenti (pena il taglio del 10% a saldo).
⚠️ Il template del Ministero **non chiede i dati dei genitori**: quelli servono per iscrizione e
consensi e restano alla cooperativa.

## Le ore
Si segnano le presenze e le ore di ogni **sessione** di attività (minori presenti + ore degli
operatori). L'app **somma da sola** le ore erogate per minore → è il numero che va a ReGiS.
La regola sta in `ore.py` (un posto solo), così schermata ed export dicono la stessa cifra.

## I file di questa cartella (fondamenta, già provate)
- `codice_fiscale.py` — valida il CF, ricava data/genere/età, controlla la fascia 11-17, trova i doppioni.
- `ore.py` — somma le ore erogate per minore e per operatore.
- `regis.py` — costruisce la matrice del template ministeriale **ed** elenca i problemi prima dell'invio.
- `schema.sql` — il modello dati (minori, genitori, attività, sessioni, presenze, ore).
- `test_logica.py` — le prove su dati **inventati** (nessun minore reale). Esito: tutte verdi.

⚠️ **Mai dati reali di minori** in questi file, nei test, nei controlli o nella memoria.

## Cosa manca (prossimi passi)
1. **Backend FastAPI** (come diario/contabilità): auth su invito con i 4 ruoli, rotte per
   anagrafica/iscrizioni/attività/ore, rotta di export; migrazioni alembic dallo `schema.sql`.
2. **Schermate** dentro l'app: login, elenco minori + scheda, iscrizione con consensi, attività e
   presenze (operatore), vista genitore.
3. **Deploy**: un servizio Render nuovo (`apayaye-api`) + un database **Neon in UE**.

## Impianto da fare una volta
- Creare il database **Neon** (regione UE) e incollare la stringa in `DATABASE_URL` su Render.
- Creare il servizio Render del backend Apayaye.
- Primo utente **admin** su invito; poi da lì si invitano ufficio, operatori, genitori.
- Dati di minori: conservare informativa privacy e registro dei trattamenti (il titolare è la cooperativa).

## Rendicontazione: collegare Dropbox (facoltativo)
La schermata **Rendicontazione** apre ogni voce con i collegamenti alle cartelle
del progetto su Dropbox. Se si collega Dropbox al server, sotto ogni cartella
compare anche **l'elenco dei file veri** (anche con i nomi dei minori), che si
legge **solo a chi ha fatto l'accesso** e **non sta mai nel codice** (la app web
è pubblica). Se non lo si collega, restano i collegamenti alle cartelle: niente
si rompe.

Come collegarlo (variabili d'ambiente su Render, servizio del backend):
1. Su dropbox.com/developers crea un'app (Scoped access, tipo *Full Dropbox*),
   con i permessi **`files.metadata.read`** (elencare i file), **`files.content.read`**
   (aprirli) e **`files.content.write`** (caricare nuovi file dall'app nella cartella
   giusta). Dopo aver aggiunto/cambiato i permessi, **rigenera il refresh token**.
2. Genera un **refresh token** e imposta su Render:
   - `DROPBOX_REFRESH_TOKEN`, `DROPBOX_APP_KEY`, `DROPBOX_APP_SECRET`
   - (in alternativa, solo per prove: `DROPBOX_TOKEN` = token diretto, che scade)
3. Se la cartella del progetto è **condivisa in uno spazio team**, imposta anche
   `DROPBOX_PATH_ROOT` con l'id del namespace (per Apayaye: `12830409123`).
4. La cartella del progetto è già impostata (`APAYAYE_ROOT`); l'endpoint
   `GET /rendicontazione/documenti` legge **solo** dentro quella cartella.

## I fascicoli ReGiS (v3.6)
- **Ricevuta e Allegato G sono quelli FIRMATI che l'operatore carica** in «I miei documenti» (tipo + mese obbligatorio),
  uniti in un PDF da `monta_pdf.py` (PDF, JPG, PNG, HEIC). L'app non ne genera più: una copia non firmata non vale. Se
  mancano, il pezzo 2 non si scrive e la schermata lo dice; il bonifico si scrive lo stesso.
- **L'app non sa se un file è firmato**: lo guarda l'ufficio con «Vedi».
- **Dove vanno** (Linee guida 2025 pag. 50-52, Circolare 2026 pag. 8-11): 1 Bonifico → Pagamenti a costi reali, categoria
  «Quietanza»; 2 Ricevuta e Allegato G → Giustificativi di spesa; 3 F24 → Lista Allegati Rendiconto, con il prospetto.
- **L'Allegato G lo compila l'operatore**, sul modello del Ministero (Gianluca, 23/12/2026): l'app NON lo genera, né
  compilato né dalle timbrature. Dalla v3.6 i pulsanti che lo stampavano non ci sono più. Non rimetterli.
- Un fascicolo già scritto non si sostituisce: chi ha già il pezzo 2 lo tiene.
- **Nome e cartella** seguono lo schema della cartella vera: `…per ReGiS AAAA/AAAA MM - Mese/NN - AAAA MM GG -
  Apayaye - GdV - Cognome N. - mese - k Pezzo - importo.pdf`. Data, cartella e anno sono quelli del **pagamento**: la
  data del bonifico si scrive nella schermata, perché nei nomi di «Tutti i bonifici» non c'è.
- **Il numero** prosegue dal più alto già usato nell'anno. Rifare un mese non crea doppioni: chi c'è già tiene il suo
  numero e riceve solo i pezzi mancanti. Se Dropbox non risponde non si scrive niente (o si ripartirebbe da 01).
- **Bonifico e F24** si riconoscono dall'importo al centesimo: l'F24 porta nel nome il mese del versamento, non del lavoro.
- **Gli orari** sono quelli italiani (`at time zone 'Europe/Rome'`), non quelli del server.
- Prove: `python3 apayaye/gestione/test_fascicoli.py` (con `PG_PROVA=postgresql+psycopg://…` anche le rotte, su un
  archivio di prova **vuoto**).

## Il collegamento con l'app di contabilità (v3.4)
`GET /ponte/riepilogo`, sola lettura, **solo totali** (minori, ore, indicatori, ore e compensi per incarico e mese).
Si apre mettendo la stessa chiave (almeno 24 caratteri) su Render: `APAYAYE_PONTE_CHIAVE` nel servizio **Giostra
Digital Lab**, `GESTIONE_APAYAYE_CHIAVE` in quello della **contabilità**. Senza chiave è chiuso.
