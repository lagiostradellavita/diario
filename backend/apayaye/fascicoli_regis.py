"""Montaggio dei fascicoli ReGiS (funzioni pure).

Una VOCE di spesa del personale (lavoratore autonomo) in un mese ha tre
giustificativi: 1 Bonifico, 2 Ricevuta e Allegato G, 3 F24. Bonifico e F24 sono
file gia' presenti su Dropbox nella cartella "Tutti i bonifici", nominati cosi':

    Apayaye - <Cognome> - <mese> <anno> - <importo>.pdf          (bonifico)
    Apayaye - F24 <Cognome> - <mese> <anno> - <importo>.pdf      (F24)

dove <mese> puo' essere uno o piu' mesi ("gen feb 2026") o la forma "MM-AAAA".
Questo modulo: (a) legge quei nomi, (b) abbina a ogni voce il suo bonifico e il
suo F24, (c) dice quali documenti caricati dall'operatore fanno il pezzo 2.
Nessuna rete, nessun dato scritto a mano nel codice."""
import re
import unicodedata
from datetime import date
from typing import List, Optional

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


# Il pezzo 2 si monta dai documenti che l'operatore carica in "I miei documenti".
DOC_MESE = ("ricevuta", "ricevuta_allegato_g", "allegato_g")      # anche l'ordine delle pagine

# Dove va ogni pezzo su ReGiS (Linee guida 2025, pag. 50-52; Circolare 2026, pag. 8-11).
REGIS = {1: "Pagamenti a costi reali, come \u00abQuietanza\u00bb",
         2: "Giustificativi di spesa",
         3: "Lista Allegati Rendiconto, con il prospetto per persona"}


def leggi_periodo(s: str) -> Optional[str]:
    """Il mese di un documento come 'AAAA-MM', o None. Accetta quello che manda la
    schermata ('2026-11') e quello che si scriveva a mano ('nov 2026',
    'Novembre 2026', '11/2026'). Due mesi insieme = None: l'Allegato G e' mensile."""
    t = _norm(s)
    m = re.match(r"^(20\d{2})[-/](\d{1,2})$", t)
    if m:
        a, mm = int(m.group(1)), int(m.group(2))
    else:
        m = re.match(r"^(\d{1,2})[-/ ](20\d{2})$", t)
        if m:
            mm, a = int(m.group(1)), int(m.group(2))
        else:
            m = re.match(r"^([a-z]+)\.? (20\d{2})$", t)
            if not m or not (m.group(1) in MESI or m.group(1) in MESI_LUNGO[1:]):
                return None
            mm, a = MESI[m.group(1)[:3]], int(m.group(2))
    return "%d-%02d" % (a, mm) if 1 <= mm <= 12 else None


def documenti_del_mese(docs: List[dict]) -> dict:
    """I documenti caricati di UNA persona per UN mese: in che ordine si montano e
    che cosa manca. Un file unico ('ricevuta e Allegato G') vale per tutti e due."""
    c = {d["tipo"] for d in docs}
    insieme = "ricevuta_allegato_g" in c
    manca = []
    if not insieme and "ricevuta" not in c:
        manca.append("ricevuta firmata")
    if not insieme and "allegato_g" not in c:
        manca.append("Allegato G firmato")
    ordine = sorted((d for d in docs if d["tipo"] in DOC_MESE), key=lambda d: (DOC_MESE.index(d["tipo"]), d["id"]))
    return {"file": ordine, "manca": manca}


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
