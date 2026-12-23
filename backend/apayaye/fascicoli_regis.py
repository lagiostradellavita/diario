"""Montaggio dei fascicoli ReGiS (funzioni pure).

Una VOCE di spesa del personale (lavoratore autonomo) in un mese ha tre
giustificativi: 1 Bonifico, 2 Ricevuta e Allegato G, 3 F24. Bonifico e F24 sono
file gia' presenti su Dropbox nella cartella "Tutti i bonifici", nominati cosi':

    Apayaye - <Cognome> - <mese> <anno> - <importo>.pdf          (bonifico)
    Apayaye - F24 <Cognome> - <mese> <anno> - <importo>.pdf      (F24)

dove <mese> puo' essere uno o piu' mesi ("gen feb 2026") o la forma "MM-AAAA".
Questo modulo: (a) legge quei nomi, (b) abbina a ogni voce il suo bonifico e il
suo F24, (c) prepara il testo di Ricevuta e Allegato G per il generatore PDF.
Nessuna rete, nessun dato scritto a mano nel codice."""
import re
import unicodedata
from datetime import date
from typing import List, Optional

from .pdf_semplice import Riga

MESI = {"gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6,
        "lug": 7, "ago": 8, "set": 9, "ott": 10, "nov": 11, "dic": 12}
MESI_NOME = {v: k for k, v in MESI.items()}
MESI_LUNGO = ["", "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
              "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]

# Nomi che NON sono persone (distinte cumulative, riepiloghi, fornitori, partner).
_SALTA = ("distinta", "riepilogo", "disposizion", "sepa", "quota parte",
          "national pen", "agriconsulting", "bocs", "come si chiamavano")


def _senza_accenti(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _norm(s: str) -> str:
    return _senza_accenti((s or "").strip().lower())


def importo_it(s: str) -> Optional[float]:
    """'1.264,00' -> 1264.0 ; '€' e spazi ignorati. None se non e' un numero."""
    t = re.sub(r"[^0-9.,-]", "", s or "")
    if not t:
        return None
    t = t.replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def _parse_mese_anno(token: str):
    """Torna (mesi:[int], anno:int) o None. Accetta 'mag 2026', 'gen feb 2026',
    '03-2026'."""
    token = token.strip().lower()
    m = re.match(r"^(\d{1,2})-(\d{4})$", token)
    if m:
        mm = int(m.group(1))
        if 1 <= mm <= 12:
            return [mm], int(m.group(2))
        return None
    pezzi = token.split()
    mesi, anno = [], None
    for p in pezzi:
        if p in MESI:
            mesi.append(MESI[p])
        elif re.match(r"^\d{4}$", p):
            anno = int(p)
    if mesi and anno:
        return mesi, anno
    return None


def analizza_fonte(nome: str, path: str = "") -> Optional[dict]:
    """Legge il nome di un file di 'Tutti i bonifici'. None se non e' un
    giustificativo di una persona."""
    base = re.sub(r"\.pdf$", "", nome or "", flags=re.I)
    parti = [p.strip() for p in base.split(" - ")]
    if len(parti) < 3 or _norm(parti[0]) != "apayaye":
        return None
    persona_raw = parti[1]
    pl = _norm(persona_raw)
    if any(s in pl for s in _SALTA) or pl in ("f24", ""):
        return None
    if pl.startswith("f24 "):
        tipo, persona = "f24", persona_raw[4:].strip()
    else:
        tipo, persona = "bonifico", persona_raw
    if any(s in _norm(persona) for s in _SALTA) or not persona:
        return None
    mesi, anno, importo = None, None, None
    for p in parti[2:]:
        ma = _parse_mese_anno(p)
        if ma:
            mesi, anno = ma
        else:
            imp = importo_it(p)
            if imp is not None:
                importo = imp
    if not mesi:
        return None
    return {"tipo": tipo, "persona": persona, "mesi": mesi, "anno": anno,
            "importo": importo, "nome": nome, "path": path}


def _persona_combacia(persona: str, cognome: str, nome: str, ambiguo: bool) -> bool:
    """Il cognome deve comparire nel nome del file; se nella cartella ci sono piu'
    persone con lo stesso cognome (ambiguo), serve anche il nome."""
    tok = _norm(persona).split()
    # Un cognome di due parole ("Lo Verde") sta in due pezzi del nome.
    cog = _norm(cognome).split()
    if not cog or any(c not in tok for c in cog):
        return False
    if ambiguo:
        nn = _norm(nome).split()
        return bool(nn) and nn[0] in tok
    return True


def _dopo(mese: int, anno: int, m2: int, a2: int) -> int:
    """Di quanti mesi (m2, a2) viene dopo (mese, anno)."""
    return (a2 * 12 + m2) - (anno * 12 + mese)


def abbina(voce: dict, fonti: List[dict], tipo: str) -> Optional[dict]:
    """Trova il file (bonifico o F24) della voce, o None.

    Il mese nel nome NON basta: sui file veri il bonifico porta di solito il mese
    del lavoro, ma l'F24 porta quello del VERSAMENTO (l'F24 di aprile si chiama
    "mag 2026"). Scegliere per mese e importo "piu' vicino" metteva nel fascicolo
    di maggio l'F24 di aprile. Quindi decide l'importo, al centesimo, fra i file
    della persona dal mese del lavoro ai due successivi; a parita' il mese piu'
    vicino. Un file di piu' mesi insieme ("gen feb 2026") che comprende il mese
    vale anche con un importo diverso: e' il pagamento cumulativo."""
    cognome, nome = voce.get("cognome", ""), voce.get("nome", "")
    mese, anno = voce.get("mese"), voce.get("anno")
    cg = _norm(cognome)
    nomi_con_cognome = set()
    for f in fonti:
        tk = _norm(f["persona"]).split()
        if cg and all(c in tk for c in cg.split()):
            nomi_con_cognome.add(" ".join(tk))
    ambiguo = len(nomi_con_cognome) > 1
    atteso = voce.get("netto") if tipo == "bonifico" else voce.get("ritenuta")
    esatti, cumulativi = [], []
    for f in fonti:
        if f["tipo"] != tipo or not _persona_combacia(f["persona"], cognome, nome, ambiguo):
            continue
        dist = [_dopo(mese, anno, m, f["anno"]) for m in f["mesi"]]
        vicini = [d for d in dist if 0 <= d <= 2]
        imp = f.get("importo")
        if vicini and imp is not None and atteso is not None and abs(imp - atteso) < 0.005:
            esatti.append((min(vicini), f))
        elif len(f["mesi"]) > 1 and 0 in dist:
            cumulativi.append(f)
    if esatti:
        esatti.sort(key=lambda x: x[0])
        return esatti[0][1]
    return cumulativi[0] if len(cumulativi) == 1 else None


def _eur(n) -> str:
    return ("%0.2f" % (float(n or 0))).replace(".", ",") + " €"


def mese_label(mese: int, anno: int) -> str:
    return "%s %d" % (MESI_NOME.get(mese, str(mese)), anno)


def righe_allegato_g(voce: dict, intest: dict) -> List[Riga]:
    """Timesheet mensile: una riga per timbratura chiusa, con il totale."""
    rr = [Riga("Allegato G – Timesheet mensile", 16, True, 0),
          Riga("Progetto %s – CLP %s · CUP %s" % (intest.get("titolo", "Apayaye"), intest.get("clp", ""), intest.get("cup", "")), 9),
          Riga(intest.get("soggetto", ""), 9, False, 1),
          Riga("Operatore: %s %s%s" % (voce.get("cognome", ""), voce.get("nome", ""),
               ("  ·  C.F. " + voce["codice_fiscale"]) if voce.get("codice_fiscale") else ""), 11, True, 10),
          Riga("Mese: %s" % mese_label(voce["mese"], voce["anno"]), 11, False, 2),
          Riga("Giorno        Entrata   Uscita   Ore    Attività / sede", 10, True, 10)]
    tot = 0.0
    for t in voce.get("righe", []):
        tot += float(t.get("ore") or 0)
        rr.append(Riga("%-12s  %-7s  %-7s  %-5s  %s" % (
            t.get("giorno", ""), t.get("ent", ""), t.get("usc", ""),
            ("%0.2f" % float(t.get("ore") or 0)).replace(".", ","),
            (t.get("incarico", "") + (" / " + t["scuola"] if t.get("scuola") else ""))), 10))
    rr.append(Riga("Totale ore: %s" % ("%0.2f" % tot).replace(".", ","), 11, True, 10))
    rr.append(Riga("Le ore sono calcolate dalle timbrature registrate nell'app.", 9, False, 8))
    rr.append(Riga("Data ____________   Firma dell'operatore ____________________", 10, False, 20))
    return rr


def righe_ricevuta(voce: dict, intest: dict) -> List[Riga]:
    lordo = float(voce.get("lordo") or 0)
    rit = float(voce.get("rit") if voce.get("rit") is not None else 0.20)
    ritimp = lordo * rit
    netto = lordo - ritimp
    bollo = lordo > 77.47
    comm = intest.get("soggetto", "")
    piva = intest.get("committente_piva") or ""
    cf = intest.get("committente_cf") or ""
    rr = [Riga("Ricevuta per prestazione di lavoro autonomo occasionale", 15, True, 0),
          Riga("Progetto %s – CLP %s · CUP %s" % (intest.get("titolo", "Apayaye"), intest.get("clp", ""), intest.get("cup", "")), 9, False, 6),
          Riga("Il/La sottoscritto/a %s %s%s" % (voce.get("cognome", ""), voce.get("nome", ""),
               ("  ·  C.F. " + voce["codice_fiscale"]) if voce.get("codice_fiscale") else ""), 11, True, 10)]
    if voce.get("indirizzo"):
        rr.append(Riga(voce["indirizzo"], 10))
    if voce.get("iban"):
        rr.append(Riga("IBAN %s" % voce["iban"], 10))
    rr.append(Riga("emette ricevuta a favore di %s%s%s" % (
        comm, ("  ·  P. IVA " + piva) if piva else "",
        ("  ·  C.F. " + cf) if cf else ""), 11, False, 10))
    rr.append(Riga("per l'attività svolta nel mese di %s nell'ambito del progetto %s." % (
        mese_label(voce["mese"], voce["anno"]), intest.get("titolo", "Apayaye")), 11, False, 8))
    rr.append(Riga("Compenso lordo:         %s" % _eur(lordo), 11, True, 12))
    rr.append(Riga("Ritenuta d'acconto (%d%%): – %s" % (round(rit * 100), _eur(ritimp)), 11))
    rr.append(Riga("Netto a pagare:          %s" % _eur(netto), 12, True, 2))
    if bollo:
        rr.append(Riga("Marca da bollo da 2,00 € assolta (compenso superiore a 77,47 €).", 10, False, 8))
    rr.append(Riga("Compenso non soggetto a IVA. Prestazione di lavoro autonomo occasionale ai sensi "
                   "dell'art. 2222 c.c. e dell'art. 67, comma 1, lett. l) del TUIR; attività svolta in "
                   "via del tutto occasionale e non abituale.", 9, False, 10))
    rr.append(Riga("Data ____________   Firma ____________________", 10, False, 20))
    return rr


def _importo_nome(importo) -> str:
    """1264.0 -> '1.264,00', come nei nomi gia' in archivio."""
    return ("{:,.2f}".format(float(importo or 0))).replace(",", "#").replace(".", ",").replace("#", ".")


def persona_breve(cognome: str, nome: str, esteso: bool = False) -> str:
    """'Rossi Anna' -> 'Rossi A.', come nei nomi gia' in archivio. `esteso` quando
    due persone darebbero lo stesso nome breve."""
    if esteso:
        return ((cognome or "").strip() + " " + (nome or "").strip()).strip()
    ini = (nome or "").strip()[:1].upper()
    return (cognome or "").strip() + ((" " + ini + ".") if ini else "")


def _mese_nel_nome(voce: dict, pagato: date) -> str:
    """Il mese del lavoro. L'anno si scrive solo se il pagamento e' di un altro anno."""
    m = MESI_NOME[voce["mese"]]
    return m if voce["anno"] == pagato.year else "%s %d" % (m, voce["anno"])


def nome_regis(numero: int, voce: dict, pagato: date, k: int, etichetta: str, importo) -> str:
    """Il nome del file, IDENTICO allo schema della cartella ReGiS:
    'NN - AAAA MM GG - Apayaye - GdV - Cognome N. - mese - k Etichetta - importo.pdf'
    dove la data e' quella del PAGAMENTO."""
    return "%02d - %s - Apayaye - GdV - %s - %s - %d %s - %s.pdf" % (
        numero, pagato.strftime("%Y %m %d"), persona_breve(voce.get("cognome", ""), voce.get("nome", ""), bool(voce.get("omonimo"))),
        _mese_nel_nome(voce, pagato), k, etichetta, _importo_nome(importo))


_NOME_REGIS = re.compile(
    r"^(\d{1,4}) - (\d{4}) (\d{2}) (\d{2}) - Apayaye - GdV - (.+?) - ([a-z ]+?)(?: (\d{4}))? - (\d) .+\.pdf$", re.I)


def leggi_nome_regis(nome: str) -> Optional[dict]:
    """Legge un nome gia' in cartella: {numero, persona, mesi, anno, pezzo, pagato}."""
    m = _NOME_REGIS.match(nome or "")
    if not m:
        return None
    try:
        pagato = date(int(m.group(2)), int(m.group(3)), int(m.group(4)))
    except ValueError:
        return None
    mesi = [MESI[x] for x in m.group(6).lower().split() if x in MESI]
    return {"numero": int(m.group(1)), "persona": m.group(5), "mesi": mesi,
            "anno": int(m.group(7) or m.group(2)), "pezzo": int(m.group(8)), "pagato": pagato}


def ultimo_numero(nomi: List[str]) -> int:
    """Il numero piu' alto gia' usato nell'anno, da qualunque file numerato della
    cartella (anche delle quote dei partner): un numero non si riusa mai.
    I nomi di cartella ('10 - Quote partner', '2026 05 - Maggio') non arrivano qui."""
    mx = 0
    for n in nomi:
        m = re.match(r"^(\d{1,4}) - ", n or "")
        if m:
            mx = max(mx, int(m.group(1)))
    return mx


def gia_presente(voce: dict, letti: List[dict]) -> dict:
    """Il fascicolo di questa voce se e' gia' in cartella: {numero, pezzi, pagato}.
    numero None = non c'e'. 'Rossi A.' e 'Rossi' sono la stessa persona solo se
    l'iniziale non dice il contrario; se in archivio ci sono due 'Rossi A.' vale
    solo il nome per intero."""
    cog, ini = _norm(voce.get("cognome", "")), _norm(voce.get("nome", ""))[:1]
    intero = (cog + " " + _norm(voce.get("nome", ""))).strip()
    numero, pezzi, pagato = None, set(), None
    for x in letti:
        p = _norm(x["persona"])
        m = re.match(r"^(.*?)(?: ([a-z])\.)?$", p)
        base, i2 = m.group(1), m.group(2)
        breve = base == cog and not (i2 and ini and i2 != ini) and not voce.get("omonimo")
        if p != intero and not breve:
            continue
        if voce["mese"] not in x["mesi"] or x["anno"] != voce["anno"]:
            continue
        if numero is None:
            numero, pagato = x["numero"], x["pagato"]
        if x["numero"] == numero:
            pezzi.add(x["pezzo"])
    return {"numero": numero, "pezzi": pezzi, "pagato": pagato}


def cartella_con_anno(percorso: str, anno: int) -> str:
    """La cartella dell'anno giusto: cambia l'anno in fondo al percorso
    ('... per ReGiS 2026' -> '... per ReGiS 2027'). Senza un anno in fondo resta com'e'."""
    return re.sub(r"\b20\d{2}$", str(anno), percorso.rstrip("/"))


def cartella_pagamento(base: str, pagato: date) -> str:
    """'<base dell'anno>/AAAA MM - Mese', col mese del PAGAMENTO."""
    return "%s/%d %02d - %s" % (cartella_con_anno(base, pagato.year), pagato.year, pagato.month,
                                MESI_LUNGO[pagato.month].capitalize())


def cartella_competenza(base: str, mese: int, anno: int) -> str:
    """'<base dell'anno>/MM - Mese AAAA', col mese del LAVORO."""
    return "%s/%02d - %s %d" % (cartella_con_anno(base, anno), mese, MESI_LUNGO[mese].capitalize(), anno)
