"""Fascicoli ReGiS: dalla ricevuta e dall'Allegato G FIRMATI che l'operatore ha
caricato (mai rigenerati: una copia non firmata non vale), piu' i bonifici e gli
F24 che stanno su Dropbox, monta i fascicoli numerati e li scrive
nella cartella ReGiS. Solo ufficio/admin. Niente dati di persone nel codice:
tutto viene dall'archivio e da Dropbox al momento."""
from datetime import date, datetime
from typing import Dict, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text

from ..deps import get_session, richiedi
from ..config import settings
from .. import dropbox_ls, fascicoli_regis as FR
from ..monta_pdf import monta

router = APIRouter(prefix="/fascicoli-regis", tags=["fascicoli"])

SOLO_UFFICIO = richiedi("ufficio", "admin")


def _fonte_path() -> str:
    return settings.fascicoli_fonte_path or (settings.apayaye_root + "/08 - Rendicontazione/Tutti i bonifici")


def _dest_path(anno: int) -> str:
    """La cartella dei fascicoli ReGiS dell'anno del PAGAMENTO."""
    return FR.cartella_con_anno(settings.fascicoli_dest_path or (
        settings.apayaye_root + "/08 - Rendicontazione/09 - Fascicoli per ReGis/00 - Giustificativi per ReGiS 2026"), anno)


def _dest_mese_base(anno: int) -> str:
    return FR.cartella_con_anno(
        settings.fascicoli_dest_mese_base or (settings.apayaye_root + "/08 - Rendicontazione/2026"), anno)


def _oggi() -> date:
    """Il giorno in Italia: il server segue l'ora di Greenwich."""
    return datetime.now(ZoneInfo("Europe/Rome")).date()


def _voci(db, mese: str) -> list:
    """Le voci del mese (AAAA-MM): un lavoratore autonomo con ore timbrate."""
    try:
        anno, mm = int(mese[:4]), int(mese[5:7])
    except Exception:
        raise HTTPException(status_code=400, detail="Mese non valido (atteso AAAA-MM)")
    ops = db.execute(text(
        "select id, cognome, nome, codice_fiscale, ritenuta "
        "from operatori where lower(coalesce(tipo,'')) = 'autonomo' order by cognome, nome"
    )).mappings().all()
    # Due persone con lo stesso cognome e la stessa iniziale: nel nome del file va il nome intero.
    brevi: Dict[str, int] = {}
    for o in ops:
        k = FR.persona_breve(o["cognome"], o["nome"]).lower()
        brevi[k] = brevi.get(k, 0) + 1
    voci = []
    for o in ops:
        rr = db.execute(text(
            "select t.entrata at time zone 'Europe/Rome' as entrata, t.uscita at time zone 'Europe/Rome' as uscita, i.tariffa, "
            "extract(epoch from (t.uscita - t.entrata))/3600.0 as ore "
            "from timbrature t left join catalogo_incarichi i on i.id=t.incarico_id "
            "where t.operatore_id=:o and t.uscita is not null and to_char(t.entrata at time zone 'Europe/Rome','YYYY-MM')=:m "
            "order by t.entrata"
        ), {"o": o["id"], "m": mese}).mappings().all()
        if not rr:
            continue
        lordo, ore = 0.0, 0.0
        for t in rr:
            h = float(t["ore"] or 0)
            ore += h
            if t["tariffa"] is not None:
                lordo += h * float(t["tariffa"])
        if lordo <= 0:
            continue
        rit = float(o["ritenuta"]) if o["ritenuta"] is not None else 0.20
        ritimp = round(lordo * rit, 2)
        voci.append({
            "omonimo": brevi[FR.persona_breve(o["cognome"], o["nome"]).lower()] > 1,
            "operatore_id": o["id"], "cognome": o["cognome"] or "", "nome": o["nome"] or "",
            "codice_fiscale": o["codice_fiscale"],
            "mese": mm, "anno": anno, "ore": round(ore, 2),
            "lordo": round(lordo, 2), "rit": rit, "ritenuta": ritimp, "netto": round(lordo - ritimp, 2),
            "ultimo": rr[-1]["entrata"].date(),
        })
    return voci


def _documenti(db, mese: str) -> Dict[int, dict]:
    """operatore_id -> i documenti firmati del mese (senza il contenuto)."""
    per: Dict[int, list] = {}
    senza = set()
    for d in db.execute(text(
            "select id, tipo, periodo, operatore_id, nome_file, (caricato_il at time zone 'Europe/Rome')::date as il "
            "from documenti where operatore_id is not null and tipo in ('ricevuta','ricevuta_allegato_g','allegato_g')")).mappings():
        m = FR.leggi_periodo(d["periodo"])
        if m == mese:
            per.setdefault(d["operatore_id"], []).append(dict(d))
        elif m is None:             # caricato quando il mese era facoltativo: non si indovina, si dice
            senza.add(d["operatore_id"])
    out = {o: FR.documenti_del_mese(per.get(o, [])) for o in set(per) | senza}
    for o in senza:
        if out[o]["manca"]:
            out[o]["manca"].append("(c'e' un documento caricato senza il mese: va ricaricato)")
    return out


NIENTE = FR.documenti_del_mese([])


def _presto(v: dict, doc: dict) -> bool:
    """Un Allegato G caricato prima dell'ultimo turno del mese: puo' non averlo dentro."""
    return any(d["tipo"] != "ricevuta" and d["il"] < v["ultimo"] for d in doc["file"])


def _pdf_documenti(db, doc: dict) -> bytes:
    cont = {r["id"]: r["contenuto"] for r in db.execute(
        text("select id, contenuto from documenti where id = any(:i)"), {"i": [d["id"] for d in doc["file"]]}).mappings()}
    return monta([(d["nome_file"], cont.get(d["id"])) for d in doc["file"]])


def _fonti():
    """Legge i nomi di 'Tutti i bonifici' e li analizza. [] se Dropbox non c'e'."""
    if not dropbox_ls.disponibile():
        return None
    out = []
    for f in dropbox_ls.elenca(_fonte_path()):
        if f["cartella"]:
            continue
        a = FR.analizza_fonte(f["nome"], f["path"])
        if a:
            out.append(a)
    return out


@router.get("/voci")
def voci(mese: str = Query(...), u: dict = Depends(SOLO_UFFICIO), db=Depends(get_session)):
    """Il prospetto delle voci del mese, con lo stato di bonifico e F24 su Dropbox
    (se Dropbox e' collegato)."""
    vv = _voci(db, mese)
    docs = _documenti(db, mese)
    conf = dropbox_ls.disponibile()
    errore = None
    fonti = None
    if conf:
        try:
            fonti = _fonti()
        except Exception as e:
            errore = "%s: %s" % (type(e).__name__, str(e)[:200])
    out = []
    for i, v in enumerate(vv):
        bon = FR.abbina(v, fonti, "bonifico") if fonti else None
        f24 = FR.abbina(v, fonti, "f24") if fonti else None
        doc = docs.get(v["operatore_id"], NIENTE)
        out.append({
            "doc_manca": doc["manca"], "doc_file": [d["nome_file"] for d in doc["file"]], "doc_presto": _presto(v, doc),
            "n": i + 1, "operatore_id": v["operatore_id"], "cognome": v["cognome"], "nome": v["nome"],
            "codice_fiscale": v["codice_fiscale"], "ore": v["ore"], "lordo": v["lordo"],
            "ritenuta": v["ritenuta"], "netto": v["netto"],
            "bonifico": bool(bon), "bonifico_nome": bon["nome"] if bon else None,
            "f24": bool(f24), "f24_nome": f24["nome"] if f24 else None,
        })
    return {"mese": mese, "configurato": conf, "errore": errore,
            "dropbox_fonte": _fonte_path(), "dropbox_dest": _dest_path(int(mese[:4])),
            "dropbox_dest_mese": _dest_mese_base(int(mese[:4])), "voci": out}


@router.get("/anteprima")
def anteprima(mese: str = Query(...), operatore_id: int = Query(...),
              u: dict = Depends(SOLO_UFFICIO), db=Depends(get_session)):
    """Ricevuta e Allegato G caricati dall'operatore, montati come finiranno nel fascicolo."""
    doc = _documenti(db, FR.leggi_periodo(mese) or "").get(operatore_id, NIENTE)
    if not doc["file"]:
        raise HTTPException(status_code=404, detail="L'operatore non ha ancora caricato ricevuta e Allegato G di questo mese")
    try:
        pdf = _pdf_documenti(db, doc)
    except ValueError as e:
        raise HTTPException(status_code=422, detail="Non riesco a montare il PDF: %s" % e)
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="ricevuta_allegatoG.pdf"'})


class ScriviIn(BaseModel):
    # operatore_id -> data del bonifico (AAAA-MM-GG): decide cartella, nome e ordine.
    pagamenti: Dict[int, Optional[date]] = {}
    prova: bool = True      # di partenza MOSTRA soltanto: chi scrive lo dice


def _piano(vv: list, fonti: list, pagamenti: dict, oggi: date, docs: dict) -> list:
    """Che cosa si scriverebbe, senza scrivere niente. I numeri proseguono da quelli
    gia' in cartella; un fascicolo che c'e' gia' tiene il suo numero e riceve solo i
    pezzi che gli mancano."""
    mm, anno = vv[0]["mese"], vv[0]["anno"]
    # Un compenso di dicembre si paga a gennaio: si guardano le cartelle di tutti e due gli anni.
    anni = sorted({anno, anno + 1})
    letti, ultimo, in_regis = [], {}, set()
    for a in anni:
        nomi = [f["nome"] for f in dropbox_ls.elenca_se_esiste(_dest_path(a), True) if not f["cartella"]]
        ultimo[a] = FR.ultimo_numero(nomi)
        in_regis.update(nomi)
        letti += [x for x in map(FR.leggi_nome_regis, nomi) if x]
    cart_mese = FR.cartella_competenza(_dest_mese_base(anno), mm, anno)
    nel_mese = {f["nome"] for f in dropbox_ls.elenca_se_esiste(cart_mese) if not f["cartella"]}

    righe = []
    for v in vv:
        riga = {"operatore_id": v["operatore_id"], "operatore": (v["cognome"] + " " + v["nome"]).strip(),
                "n": None, "file": [], "gia": 0, "scritti": [], "mancanti": [], "errore": None, "saltato": None,
                "avviso": None}
        righe.append((v, riga))
        c_e = FR.gia_presente(v, letti)
        pagato = c_e["pagato"] or pagamenti.get(v["operatore_id"])
        if not pagato:
            riga["saltato"] = "manca la data del bonifico"
        elif not c_e["pagato"] and not (date(anno, mm, 1) <= pagato <= oggi):
            riga["saltato"] = "la data del bonifico non torna: e' prima del mese di lavoro o nel futuro"
        elif pagato.year not in ultimo:
            riga["saltato"] = "il bonifico e' di oltre un anno dopo: controlla la data"
        riga["_pagato"], riga["_c_e"] = pagato, c_e
        if riga["saltato"] is None:
            riga["n"] = c_e["numero"]
    # I numeri nuovi seguono la data del pagamento, come in archivio.
    nuovi = [(v, r) for v, r in righe if not r["saltato"] and r["n"] is None]
    for v, r in sorted(nuovi, key=lambda x: (x[1]["_pagato"], x[0]["cognome"].lower(), x[0]["nome"].lower())):
        ultimo[r["_pagato"].year] += 1
        r["n"] = ultimo[r["_pagato"].year]
    for v, r in righe:
        pagato, c_e = r.pop("_pagato"), r.pop("_c_e")
        if r["saltato"]:
            continue
        r["pagato"] = pagato.isoformat()
        rit = bool(v["ritenuta"] and v["ritenuta"] > 0)
        bon = FR.abbina(v, fonti, "bonifico")
        f24 = FR.abbina(v, fonti, "f24") if rit else None
        if not bon and 1 not in c_e["pezzi"]:
            r["mancanti"].append("bonifico")
        if rit and not f24 and 3 not in c_e["pezzi"]:
            r["mancanti"].append("F24")
        doc = docs.get(v["operatore_id"], NIENTE)
        pezzi = []
        if not doc["manca"]:
            pezzi.append((2, "Ricevuta e Allegato G", v["lordo"], None))
            if 2 not in c_e["pezzi"] and _presto(v, doc):
                r["avviso"] = "l'Allegato G e' stato caricato prima dell'ultimo turno del mese: controlla che ci sia"
        elif 2 not in c_e["pezzi"]:
            r["mancanti"] += doc["manca"]
        if bon:
            pezzi.append((1, "Bonifico", bon.get("importo") or v["netto"], bon["path"]))
        if f24:
            pezzi.append((3, "F24", f24.get("importo") or v["ritenuta"], f24["path"]))
        cart = FR.cartella_pagamento(_dest_path(pagato.year), pagato)
        for k, et, imp, src in sorted(pezzi):
            nome = FR.nome_regis(r["n"], v, pagato, k, et, imp)
            if k in c_e["pezzi"]:
                r["gia"] += 1
            else:
                r["file"].append({"cartella": cart, "nome": nome, "da": src, "pezzo": et, "regis": FR.REGIS[k]})
            if nome in nel_mese:
                r["gia"] += 1
            elif k not in c_e["pezzi"] or nome in in_regis:
                # Scritto dall'app di la' e non di qua: una scrittura interrotta a meta'. Se invece di
                # la' c'e' un file fatto a mano (altro nome), qui non si aggiunge una copia.
                r["file"].append({"cartella": cart_mese, "nome": nome, "da": src, "pezzo": et, "regis": FR.REGIS[k]})
    return righe


@router.post("/scrivi")
def scrivi(dati: Optional[ScriviIn] = None, mese: str = Query(...),
           u: dict = Depends(SOLO_UFFICIO), db=Depends(get_session)):
    """Monta i fascicoli del mese nelle DUE cartelle chieste da Gianluca ('sia dentro
    2026 divisa per mesi, sia dentro fascicoli per Regis'). Con prova=true (di
    partenza) dice soltanto che cosa scriverebbe. Rifarlo non crea doppioni."""
    dati = dati or ScriviIn()
    if not dropbox_ls.disponibile():
        raise HTTPException(status_code=400, detail="Dropbox non e' collegato: impostalo su Render (vedi COLLEGARE-DROPBOX.md).")
    vv = _voci(db, mese)
    if not vv:
        raise HTTPException(status_code=400, detail="Nessuna voce (lavoratori autonomi con ore) in questo mese")
    try:
        fonti = _fonti()
        docs = _documenti(db, mese)
        righe = _piano(vv, fonti, dati.pagamenti, _oggi(), docs)
    except Exception as e:
        # Senza sapere che cosa c'e' gia' non si numera: meglio fermarsi che ripartire da 01.
        raise HTTPException(status_code=400, detail="Non riesco a leggere le cartelle su Dropbox, quindi non scrivo niente: %s: %s"
                            % (type(e).__name__, str(e)[:200]))
    if not dati.prova:
        for v, r in righe:
            pdf = None
            for f in r["file"]:
                try:
                    if f["da"]:
                        dropbox_ls.copia(f["da"], f["cartella"] + "/" + f["nome"], autorename=False)
                    else:
                        pdf = pdf or _pdf_documenti(db, docs[v["operatore_id"]])
                        dropbox_ls.carica(f["cartella"], f["nome"], pdf, autorename=False)
                    f["fatto"] = True
                    if f["pezzo"] not in r["scritti"]:
                        r["scritti"].append(f["pezzo"])
                except Exception as e:
                    f["fatto"] = False
                    r["errore"] = "%s: %s" % (f["pezzo"], e if isinstance(e, ValueError) else "%s: %s" % (type(e).__name__, str(e)[:200]))
    return {"mese": mese, "prova": dati.prova, "esito": [r for _, r in righe]}
