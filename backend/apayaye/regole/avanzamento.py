# -*- coding: utf-8 -*-
"""Avanzamento del progetto Apayaye: quanto si e' fatto di quello che era a piano,
per le SPESE (voce di costo per voce di costo) e per gli INDICATORI del Ministero.

E' la stessa domanda del foglio «Avanzamento» di «Spese Apayaye.xlsx»: ore a piano,
ore fatte, importo a piano, importo maturato, percentuale. Qui la risposta nasce dai
dati dell'app (catalogo degli incarichi + timbrature chiuse), non da un foglio.

⚠ La percentuale NON si taglia a 100: se una voce ha gia' speso piu' del piano si deve
vedere, e' l'informazione piu' importante della riga. La barra invece si ferma a 100,
perche' e' un disegno.

⚠ Dove il piano non c'e' (ore_monte vuoto) la percentuale e' None, non 0: «non si sa»
e «zero» sono due cose diverse, e uno zero farebbe credere che non si e' fatto niente.

Funzioni pure: niente database, niente rete.
"""

# Target ufficiali, dal file del Ministero «J54C25000220004__Indicatori_Target_02122025.xlsx»
# (cartella «10 - Regis» del progetto). Valore programmato, colonna D.
TARGET = {
    "minori_supportati": 140,       # NR. DI MINORI SUPPORTATI
    "organizzazioni": 2,            # NR. DI ORGANIZZAZIONI COINVOLTE
}


def _num(v):
    try:
        if v is None or v == "":
            return 0.0
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def percentuale(fatto, piano):
    """Quanto si e' fatto di quello che era a piano. None se il piano non c'e'."""
    p = _num(piano)
    if p <= 0:
        return None
    return round(_num(fatto) / p * 100.0, 1)


def larghezza_barra(perc):
    """Quanto riempire la barra, 0-100. Una percentuale che non si sa non riempie niente."""
    if perc is None:
        return 0.0
    return round(min(max(perc, 0.0), 100.0), 1)


def riga_spesa(inc, ore_fatte):
    """Una voce di costo: piano, fatto, residuo e percentuale.

    `inc` e' una riga di catalogo_incarichi (codice, descrizione, ruolo, partner,
    tariffa, ore_monte); `ore_fatte` sono le ore gia' timbrate su quella voce.
    """
    tariffa = _num(inc.get("tariffa"))
    piano_ore = inc.get("ore_monte")
    fatte = round(_num(ore_fatte), 2)
    imp_piano = round(_num(piano_ore) * tariffa, 2) if piano_ore not in (None, "") else None
    imp_fatto = round(fatte * tariffa, 2)
    perc = percentuale(fatte, piano_ore)
    return {
        "codice": inc.get("codice") or "",
        "descrizione": (inc.get("descrizione") or "").strip(),
        "ruolo": inc.get("ruolo") or "",
        "partner": inc.get("partner") or "GdV",
        "tariffa": round(tariffa, 2),
        "ore_piano": round(_num(piano_ore), 2) if piano_ore not in (None, "") else None,
        "ore_fatte": fatte,
        "ore_residue": (round(_num(piano_ore) - fatte, 2) if piano_ore not in (None, "") else None),
        "importo_piano": imp_piano,
        "importo_fatto": imp_fatto,
        "importo_residuo": (round(imp_piano - imp_fatto, 2) if imp_piano is not None else None),
        "percentuale": perc,
        "barra": larghezza_barra(perc),
        "oltre_il_piano": bool(perc is not None and perc > 100.0),
        "senza_piano": piano_ore in (None, ""),
    }


def totale(righe):
    """Il totale di un gruppo di voci. Le voci senza piano entrano nel FATTO ma non nel PIANO:
    se no il totale direbbe che si e' speso piu' del previsto solo perche' un piano manca."""
    op = sum(r["ore_piano"] or 0.0 for r in righe)
    of = sum(r["ore_fatte"] for r in righe)
    ip = sum(r["importo_piano"] or 0.0 for r in righe)
    i_f = sum(r["importo_fatto"] for r in righe)
    perc = percentuale(i_f, ip)
    return {
        "voci": len(righe),
        "ore_piano": round(op, 2), "ore_fatte": round(of, 2),
        "ore_residue": round(op - of, 2),
        "importo_piano": round(ip, 2), "importo_fatto": round(i_f, 2),
        "importo_residuo": round(ip - i_f, 2),
        "percentuale": perc, "barra": larghezza_barra(perc),
        "senza_piano": sum(1 for r in righe if r["senza_piano"]),
    }


def riga_indicatore(nome, etichetta, valore, target=None, nota=""):
    """Un indicatore del Ministero: valore raggiunto, target, percentuale."""
    t = TARGET.get(nome) if target is None else target
    perc = percentuale(valore, t)
    return {
        "nome": nome, "etichetta": etichetta,
        "valore": valore, "target": t,
        "mancano": (max(int(t) - int(valore), 0) if t else None),
        "percentuale": perc, "barra": larghezza_barra(perc),
        "raggiunto": bool(t and valore >= t),
        "nota": nota,
    }
