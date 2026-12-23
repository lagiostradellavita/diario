"""Fascicoli ReGiS: dal lavoro dell'app (ore -> Ricevuta e Allegato G) piu' i
bonifici e gli F24 che stanno su Dropbox, monta i fascicoli numerati e li scrive
nella cartella ReGiS. Solo ufficio/admin. Niente dati di persone nel codice:
tutto viene dall'archivio e da Dropbox al momento."""
from datetime import date, datetime
from typing import Dict, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from ..deps import get_session, richiedi
from ..config import settings
from .. import dropbox_ls, fascicoli_regis as FR
from ..pdf_semplice import genera, Riga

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


def _intest() -> dict:
    return {"titolo": settings.titolo, "clp": settings.clp, "cup": settings.cup,
            "soggetto": settings.soggetto, "committente_piva": settings.committente_piva,
            "committente_cf": settings.committente_cf}


def _voci(db, mese: str) -> list:
    """Le voci del mese (AAAA-MM): un lavoratore autonomo con ore timbrate."""
    try:
        anno, mm = int(mese[:4]), int(mese[5:7])
    except Exception:
        raise HTTPException(status_code=400, detail="Mese non valido (atteso AAAA-MM)")
    ops = db.execute(text(
        "select id, cognome, nome, codice_fiscale, indirizzo, cap, comune, provincia, iban, ritenuta "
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
            "select t.entrata at time zone 'Europe/Rome' as entrata, t.uscita at time zone 'Europe/Rome' as uscita, i.descrizione as incarico, i.tariffa, s.nome as scuola, "
            "extract(epoch from (t.uscita - t.entrata))/3600.0 as ore "
            "from timbrature t left join catalogo_incarichi i on i.id=t.incarico_id "
            "left join scuole s on s.id=t.scuola_id "
            "where t.operatore_id=:o and t.uscita is not null and to_char(t.entrata at time zone 'Europe/Rome','YYYY-MM')=:m "
            "order by t.entrata"
        ), {"o": o["id"], "m": mese}).mappings().all()
        if not rr:
            continue
        lordo, ore, righe = 0.0, 0.0, []
        for t in rr:
            h = float(t["ore"] or 0)
            ore += h
            if t["tariffa"] is not None:
                lordo += h * float(t["tariffa"])
            ent = t["entrata"]
            usc = t["uscita"]
            righe.append({
                "giorno": ent.strftime("%d/%m/%Y") if isinstance(ent, datetime) else str(ent)[:10],
                "ent": ent.strftime("%H:%M") if isinstance(ent, datetime) else "",
                "usc": usc.strftime("%H:%M") if isinstance(usc, datetime) else "",
                "ore": round(h, 2), "incarico": t["incarico"] or "", "scuola": t["scuola"] or "",
            })
        if lordo <= 0:
            continue
        rit = float(o["ritenuta"]) if o["ritenuta"] is not None else 0.20
        ritimp = round(lordo * rit, 2)
        indir = " — ".join([x for x in [o["indirizzo"], ((o["cap"] or "") + " " + (o["comune"] or "")).strip(), o["provincia"]] if x and str(x).strip()])
        voci.append({
            "omonimo": brevi[FR.persona_breve(o["cognome"], o["nome"]).lower()] > 1,
            "operatore_id": o["id"], "cognome": o["cognome"] or "", "nome": o["nome"] or "",
            "codice_fiscale": o["codice_fiscale"], "indirizzo": indir, "iban": o["iban"],
            "mese": mm, "anno": anno, "ore": round(ore, 2),
            "lordo": round(lordo, 2), "rit": rit, "ritenuta": ritimp, "netto": round(lordo - ritimp, 2),
            "righe": righe,
        })
    return voci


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
        out.append({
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
    """Il PDF Ricevuta + Allegato G di una voce (per vederlo prima di scrivere)."""
    vv = [v for v in _voci(db, mese) if v["operatore_id"] == operatore_id]
    if not vv:
        raise HTTPException(status_code=404, detail="Nessuna ora per questo operatore nel mese")
    pdf = _pdf_ricevuta_allegato(vv[0])
    from fastapi.responses import Response
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="ricevuta_allegatoG.pdf"'})


def _pdf_ricevuta_allegato(v: dict) -> bytes:
    intest = _intest()
    righe = FR.righe_ricevuta(v, intest) + [Riga("", 11, False, 24)] + FR.righe_allegato_g(v, intest)
    return genera(righe)


class ScriviIn(BaseModel):
    # operatore_id -> data del bonifico (AAAA-MM-GG): decide cartella, nome e ordine.
    pagamenti: Dict[int, Optional[date]] = {}
    prova: bool = True      # di partenza MOSTRA soltanto: chi scrive lo dice


def _piano(vv: list, fonti: list, pagamenti: dict, oggi: date) -> list:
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
                "n": None, "file": [], "gia": 0, "scritti": [], "mancanti": [], "errore": None, "saltato": None}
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
        pezzi = [(2, "Ricevuta e Allegato G", v["lordo"], None)]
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
                r["file"].append({"cartella": cart, "nome": nome, "da": src, "pezzo": et})
            if nome in nel_mese:
                r["gia"] += 1
            elif k not in c_e["pezzi"] or nome in in_regis:
                # Scritto dall'app di la' e non di qua: una scrittura interrotta a meta'. Se invece di
                # la' c'e' un file fatto a mano (altro nome), qui non si aggiunge una copia.
                r["file"].append({"cartella": cart_mese, "nome": nome, "da": src, "pezzo": et})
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
        righe = _piano(vv, fonti, dati.pagamenti, _oggi())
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
                        pdf = pdf or _pdf_ricevuta_allegato(v)
                        dropbox_ls.carica(f["cartella"], f["nome"], pdf, autorename=False)
                    f["fatto"] = True
                    if f["pezzo"] not in r["scritti"]:
                        r["scritti"].append(f["pezzo"])
                except Exception as e:
                    f["fatto"] = False
                    r["errore"] = "%s: %s: %s" % (f["pezzo"], type(e).__name__, str(e)[:200])
    return {"mese": mese, "prova": dati.prova, "esito": [r for _, r in righe]}
