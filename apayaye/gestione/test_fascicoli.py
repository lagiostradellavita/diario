"""Prove dei fascicoli ReGiS, degli orari, dell'elenco dei minori e del ponte.
Dati INVENTATI. Le regole girano sempre; le rotte solo con PG_PROVA (un PostgreSQL di
prova VUOTO: se ci sono gia' tabelle si ferma)."""
import io, os, sys, urllib.error
from datetime import date

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "..", "backend"))
PG = os.environ.get("PG_PROVA")
CH = "chiave-di-prova-lunga-abbastanza"
os.environ.update({"APAYAYE_SECRET_KEY": "prova-prova-prova-prova-prova-prova", "APAYAYE_DROPBOX_TOKEN": "finto",
                   "APAYAYE_PONTE_CHIAVE": CH})
if PG:
    os.environ["APAYAYE_DATABASE_URL"] = PG
from apayaye import fascicoli_regis as FR, dropbox_ls as D  # noqa: E402

rossi = n = 0


def ok(cond, che):
    global rossi, n
    n += 1
    if not cond:
        rossi += 1
        print("  NO ", che)


def V(cog, nome, mese, anno=2026, netto=400.0, rit=100.0, **k):
    return dict(cognome=cog, nome=nome, mese=mese, anno=anno, netto=netto, ritenuta=rit, **k)


# --- nomi: la forma e' quella vera della cartella ---
ok(FR.nome_regis(39, V("Rossi", "Anna", 4), date(2026, 5, 27), 1, "Bonifico", 1264) ==
   "39 - 2026 05 27 - Apayaye - GdV - Rossi A. - apr - 1 Bonifico - 1.264,00.pdf", "nome come in archivio")
ok(" - dic 2026 - " in FR.nome_regis(1, V("Rossi", "Anna", 12), date(2027, 1, 15), 1, "Bonifico", 1), "l'anno del lavoro si scrive se diverso")
x = FR.leggi_nome_regis("35 - 2026 05 13 - Apayaye - GdV - Lo Verde S. - apr - 3 F24 (quota su modulo cumulativo da 697,60) - 108,80.pdf")
ok(x and (x["numero"], x["persona"], x["mesi"], x["pezzo"]) == (35, "Lo Verde S.", [4], 3), "legge un F24 cumulativo")
x = FR.leggi_nome_regis("10 - 2026 03 13 - Apayaye - GdV - Verdi - gen feb - 1 Bonifico - 380,00.pdf")
ok(x and x["mesi"] == [1, 2] and x["anno"] == 2026, "legge due mesi")
x = FR.leggi_nome_regis(FR.nome_regis(1, V("Rossi", "Anna", 12), date(2027, 1, 15), 2, "Ricevuta e Allegato G", 5))
ok(x and x["anno"] == 2026 and x["pagato"] == date(2027, 1, 15), "rilegge quello che scrive, a cavallo d'anno")
ok(FR.leggi_nome_regis("01 - 2026 13 40 - Apayaye - GdV - Rossi - apr - 1 Bonifico - 1,00.pdf") is None, "una data impossibile non rompe")
ok(FR.ultimo_numero(["62 - a.pdf", "07 - b.pdf", "2026 05 - Maggio", "note.txt"]) == 62, "il numero piu' alto, non l'anno")

# --- cartelle ---
B = "/x/00 - Giustificativi per ReGiS 2026"
ok(FR.cartella_pagamento(B, date(2027, 1, 9)) == "/x/00 - Giustificativi per ReGiS 2027/2027 01 - Gennaio", "cartella 2027")
ok(FR.cartella_competenza("/x/2026", 12, 2026) == "/x/2026/12 - Dicembre 2026", "dicembre resta nel 2026")
ok(FR.cartella_con_anno("/x/fissa", 2027) == "/x/fissa", "una cartella senza anno non si tocca")

# --- abbinamento: l'F24 porta il mese del versamento ---
F = [FR.analizza_fonte(t, t) for t in (
    "Apayaye - Rossi - apr 2026 - 576,00.pdf", "Apayaye - Rossi - mag 2026 - 608,00.pdf",
    "Apayaye - F24 Rossi - mag 2026 - 144,00.pdf", "Apayaye - F24 Rossi - giu 2026 - 152,00.pdf",
    "Apayaye - Lo Verde - gen feb 2026 - 665,60.pdf",
    "Apayaye - Bianchi Marco - lug 2026 - 32,00.pdf", "Apayaye - Bianchi Roberto - lug 2026 - 32,00.pdf")]
ok(FR.abbina(V("Rossi", "Anna", 5, netto=608, rit=152), F, "f24")["importo"] == 152, "maggio NON prende l'F24 di aprile")
ok(FR.abbina(V("Rossi", "Anna", 4, netto=576, rit=144), F, "f24")["importo"] == 144, "aprile trova il suo F24 anche se dice mag")
ok(FR.abbina(V("Rossi", "Anna", 5, netto=600), F, "bonifico") is None, "un importo diverso non si aggancia")
ok(FR.abbina(V("Lo Verde", "Sara", 1, netto=300), F, "bonifico")["importo"] == 665.6, "bonifico di due mesi, cognome doppio")
ok(FR.abbina(V("Bianchi", "Roberto", 7, netto=32), F, "bonifico")["persona"] == "Bianchi Roberto", "due omonimi")

# --- gia' presente ---
L = [FR.leggi_nome_regis(t) for t in ("33 - 2026 05 13 - Apayaye - GdV - Rossi A. - apr - 1 Bonifico - 576,00.pdf",
                                      "40 - 2026 05 27 - Apayaye - GdV - Verdi - apr - 2 Fattura e Allegato G - 220,00.pdf")]
g = FR.gia_presente(V("Rossi", "Anna", 4), L)
ok((g["numero"], g["pezzi"], g["pagato"]) == (33, {1}, date(2026, 5, 13)), "riconosce chi c'e' gia'")
ok(FR.gia_presente(V("Rossi", "Berta", 4), L)["numero"] is None, "un'altra iniziale e' un'altra persona")
ok(FR.gia_presente(V("Rossi", "Anna", 5), L)["numero"] is None, "un altro mese")
ok(FR.gia_presente(V("Rossi", "Anna", 4, 2027), L)["numero"] is None, "un altro anno")
ok(FR.gia_presente(V("Rossi", "Anna", 4, omonimo=True), L)["numero"] is None, "omonimi: il nome breve non basta")
ok(FR.gia_presente(V("Verdi", "Ugo", 4), L)["numero"] == 40, "nome senza iniziale")

# --- la cartella che non c'e' e Dropbox che non risponde ---
vero = D.elenca


def _err(code, corpo):
    def f(*a, **k):
        raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(corpo))
    return f


D.elenca = _err(409, b'{"error_summary":"path/not_found/.."}')
ok(D.elenca_se_esiste("/x") == [], "cartella nuova = vuota")
for c, t in ((500, b""), (429, b"too_many"), (409, b"path/restricted")):
    D.elenca = _err(c, t)
    try:
        D.elenca_se_esiste("/x"); ok(False, "un errore %s non vale vuota" % c)
    except urllib.error.HTTPError:
        ok(True, "")
D.elenca = vero

if PG:
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from apayaye.db import engine
    with engine.begin() as c:
        if c.execute(text("select count(*) from pg_tables where schemaname='public'")).scalar():
            sys.exit("PG_PROVA non e' vuoto: mi fermo")
    from apayaye import init_db
    from apayaye.main import app
    from apayaye.security import create_access_token
    from apayaye.routers import fascicoli as RF
    init_db.main()
    with engine.begin() as c:
        c.execute(text("insert into operatori(id,cognome,nome,tipo,ritenuta) values (1,'Rossi','Anna','autonomo',0.2),(2,'Verdi','Ugo','autonomo',0.2),(3,'Neri','Eva','autonomo',0.2)"))
        c.execute(text("insert into utenti(id,email,password_hash,ruolo,operatore_id) values (1,'a@x.it','x','ufficio',null),(2,'b@x.it','x','operatore',1),(3,'c@x.it','x','operatore',2)"))
        t = c.execute(text("select id from catalogo_incarichi where tariffa=20 order by id limit 1")).scalar()
        q = "insert into timbrature(operatore_id,incarico_id,entrata,uscita) values (:o,:i,:e,:u)"
        for o, e, u in ((1, "2026-11-10 15:00 Europe/Rome", "2026-11-10 17:00 Europe/Rome"),
                        (1, "2026-07-01 00:30 Europe/Rome", "2026-07-01 02:30 Europe/Rome"),
                        (2, "2026-11-11 09:00 Europe/Rome", "2026-11-11 12:00 Europe/Rome"),
                        (3, "2026-11-12 09:00 Europe/Rome", "2026-11-12 10:00 Europe/Rome")):
            c.execute(text(q), {"o": o, "i": t, "e": e, "u": u})
        c.execute(text("insert into minori(id,cognome,nome,codice_fiscale,data_nascita,genere,ore_previste,stato) values "
                       "(1,'Alfa','Uno','X1','2013-01-01','M',10,'Nuovo inserimento'),(2,'Alfano','Due','X2','2010-01-01','F',10,'Nuovo inserimento'),"
                       "(3,'Alfieri','Tre','X3','2013-01-01','M',10,'Rinunciatario')"))
        a1 = c.execute(text("select id from attivita order by id limit 1")).scalar()
        c.execute(text("insert into minore_attivita values (1,:a),(3,:a)"), {"a": a1})
    T = {k: {"Authorization": "Bearer " + create_access_token(k, r)} for k, r in ((1, "ufficio"), (2, "operatore"), (3, "operatore"))}
    cl = TestClient(app, raise_server_exceptions=False)

    # orari italiani, inverno ed estate, e il mese a mezzanotte
    with engine.connect() as c:
        r = RF._voci(c, "2026-11")[1]["righe"][0]
        ok(r["ent"] == "15:00" and r["usc"] == "17:00", "Allegato G: ora italiana d'inverno (%s)" % r["ent"])
        r = RF._voci(c, "2026-07")
        ok(len(r) == 1 and r[0]["righe"][0]["ent"] == "00:30" and r[0]["righe"][0]["giorno"] == "01/07/2026", "ora legale, e il 1 luglio e' luglio")
    ok(len(cl.get("/operatori/timbrature?mese=2026-07", headers=T[1]).json()["timbrature"]) == 1, "la vista dell'ufficio usa lo stesso mese")

    # scrittura con un Dropbox finto che tiene i file e rifiuta i doppioni
    R = "/08 - Progetti in itinere/2023 - Agenzia coesione - Apayaye/08 - Rendicontazione"
    REG = R + "/09 - Fascicoli per ReGis/00 - Giustificativi per ReGiS 2026"
    disco = {REG + "/2026 08 - Agosto/62 - 2026 08 25 - Apayaye - GdV - Bruni M. - lug - 1 Bonifico - 400,00.pdf",
             R + "/Tutti i bonifici/Apayaye - Rossi - nov 2026 - 32,00.pdf", R + "/Tutti i bonifici/Apayaye - Verdi - nov 2026 - 48,00.pdf"}

    def elenca(p, recursivo=False):
        o = [{"nome": f.split("/")[-1], "path": f, "cartella": False} for f in disco
             if f.startswith(p + "/") and (recursivo or "/" not in f[len(p) + 1:])]
        if not o:
            _err(409, b"path/not_found")()
        return o

    def metti(dest):
        if dest in disco:
            _err(409, b"path/conflict")()
        disco.add(dest)
        return {"path": dest}
    D.elenca = elenca
    D.carica = lambda c_, n_, raw, autorename=True: metti(c_ + "/" + n_)
    D.copia = lambda s_, d_, autorename=True: metti(d_)
    RF._oggi = lambda: date(2027, 1, 20)

    def scrivi(pag, prova):
        return cl.post("/fascicoli-regis/scrivi?mese=2026-11", headers=T[1], json={"pagamenti": pag, "prova": prova}).json()
    prima = set(disco)
    P = {"1": "2026-12-18", "2": "2026-12-10"}
    e = {x["operatore"]: x for x in scrivi(P, True)["esito"]}
    ok(disco == prima, "l'anteprima non scrive")
    cl.post("/fascicoli-regis/scrivi?mese=2026-11", headers=T[1])
    cl.post("/fascicoli-regis/scrivi?mese=2026-11", headers=T[1], json={"pagamenti": P})
    ok(disco == prima, "senza dire niente non si scrive")
    ok((e["Verdi Ugo"]["n"], e["Rossi Anna"]["n"]) == (63, 64), "i numeri proseguono, in ordine di pagamento")
    ok(e["Neri Eva"]["saltato"] and not e["Neri Eva"]["file"], "senza la data del bonifico si salta e si dice")
    ok(e["Rossi Anna"]["mancanti"] == ["F24"], "l'F24 che manca si dice")
    scrivi(P, False)
    ok(REG + "/2026 12 - Dicembre/64 - 2026 12 18 - Apayaye - GdV - Rossi A. - nov - 1 Bonifico - 32,00.pdf" in disco, "nella cartella del mese di pagamento")
    ok(R + "/2026/11 - Novembre 2026/64 - 2026 12 18 - Apayaye - GdV - Rossi A. - nov - 2 Ricevuta e Allegato G - 40,00.pdf" in disco, "e in quella del mese di lavoro")
    dopo = set(disco)
    ok(len(dopo) - len(prima) == 8, "quattro file per due cartelle")
    e2 = scrivi({}, False)
    ok(disco == dopo and not any(x["errore"] for x in e2["esito"]), "rifarlo non aggiunge niente")
    ok(sum(x["gia"] for x in e2["esito"]) == 8, "e dice quanti c'erano gia'")
    meta = R + "/2026/11 - Novembre 2026/63 - 2026 12 10 - Apayaye - GdV - Verdi U. - nov - 1 Bonifico - 48,00.pdf"
    disco.remove(meta)
    scrivi({}, False)
    ok(disco == dopo, "una scrittura interrotta a meta' si completa rilanciandola")
    disco.add(R + "/Tutti i bonifici/Apayaye - F24 Rossi - dic 2026 - 8,00.pdf")
    q = set(disco)
    scrivi({}, False)
    ok(sorted(f.split("/")[-1] for f in disco - q) == ["64 - 2026 12 18 - Apayaye - GdV - Rossi A. - nov - 3 F24 - 8,00.pdf"] * 2, "l'F24 arrivato dopo entra nello stesso fascicolo")
    e = {x["operatore"]: x for x in scrivi({"3": "2027-01-15"}, True)["esito"]}["Neri Eva"]
    ok(e["n"] == 1 and any("ReGiS 2027/2027 01 - Gennaio" in f["cartella"] for f in e["file"]), "pagato nel 2027: cartella 2027, si riparte da 01")
    for d_ in ("2027-03-01", "2026-10-31"):
        ok({x["operatore"]: x for x in scrivi({"3": d_}, True)["esito"]}["Neri Eva"]["saltato"], "data impossibile rifiutata: " + d_)
    D.elenca = _err(500, b"")
    q = set(disco)
    ok(cl.post("/fascicoli-regis/scrivi?mese=2026-11", headers=T[1], json={"pagamenti": {"3": "2026-12-20"}, "prova": False}).status_code == 400 and disco == q, "Dropbox muto: non si scrive")
    ok(cl.post("/fascicoli-regis/scrivi?mese=2026-11", headers=T[2], json={}).status_code == 403, "un operatore non scrive fascicoli")

    # elenco dei minori
    ok(cl.get("/presenze/contesto", headers=T[2]).json()["minori"] == [], "nessun elenco di tutti i minori")
    sid = cl.post("/presenze/sessione", headers=T[2], json={"attivita_id": a1, "data": "2026-11-10", "ore": 2}).json()["id"]
    s = "/presenze/sessione/%s" % sid
    ok([m["id"] for m in cl.get(s, headers=T[2]).json()["minori"]] == [1], "solo gli iscritti, senza i rinunciatari")
    ok([m["id"] for m in cl.get(s + "/cerca-minori?q=ALF", headers=T[2]).json()["minori"]] == [1, 2], "la ricerca per cognome")
    ok(cl.get(s + "/cerca-minori?q=al", headers=T[2]).status_code == 400, "due lettere non bastano")
    ok(cl.get(s + "/cerca-minori?q=%25%25%25", headers=T[2]).json()["minori"] == [], "nessun carattere jolly")
    ok(cl.get(s + "/cerca-minori?q=alf", headers=T[3]).status_code == 403, "non sulla sessione di un altro")
    cl.post(s + "/presenze", headers=T[2], json={"presenze": [{"minore_id": 2, "ore": 2}]})
    ok([m["id"] for m in cl.get(s, headers=T[2]).json()["minori"]] == [1, 2], "chi e' stato segnato resta in elenco")

    def nuova(chi):
        x_ = cl.post("/presenze/sessione", headers=T[chi], json={"attivita_id": a1, "data": "2026-11-17", "ore": 2}).json()["id"]
        return [m["id"] for m in cl.get("/presenze/sessione/%s" % x_, headers=T[chi]).json()["minori"]]
    ok(nuova(2) == [1, 2], "la volta dopo si ritrova chi ha gia' segnato")
    ok(nuova(3) == [1], "ma non quelli segnati da un collega")

    # ponte
    ok(cl.get("/ponte/riepilogo").status_code == 401 and cl.get("/ponte/riepilogo", headers={"X-Ponte-Chiave": "no"}).status_code == 401, "ponte chiuso senza chiave")
    ok(cl.get("/ponte/riepilogo", headers=T[1]).status_code == 401, "un accesso normale non apre il ponte")
    r = cl.get("/ponte/riepilogo", headers={"X-Ponte-Chiave": CH})
    j = r.json()
    ok(j["minori"] == 2 and j["ore_erogate"] == 2 and j["ore_previste"] == 20 and j["indicatori"]["C10"] == 2, "i totali del ponte")
    ok(sum(x["ore"] for x in j["lavoro"]) == 8 and sum(x["compenso"] for x in j["lavoro"]) == 160, "ore e compensi")
    ok(not any(w in r.text for w in ("Rossi", "Verdi", "Alfa", "X1", "cognome", "operatore_id")), "nessun nome nel ponte")
    from apayaye.config import settings
    settings.ponte_chiave = "corta"
    ok(cl.get("/ponte/riepilogo", headers={"X-Ponte-Chiave": "corta"}).status_code == 503, "una chiave corta non apre")

print("%d prove, %d rosse%s" % (n, rossi, "" if PG else " (solo le regole: manca PG_PROVA)"))
sys.exit(1 if rossi else 0)
