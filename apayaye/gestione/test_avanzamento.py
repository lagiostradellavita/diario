# -*- coding: utf-8 -*-
"""Prove dell'avanzamento. Dati INVENTATI: nessun minore, nessun operatore reale."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", "app", "regole"))
import avanzamento as A

ok = rosse = 0


def prova(nome, atteso, avuto):
    global ok, rosse
    if atteso == avuto:
        ok += 1
    else:
        rosse += 1
        print("  ROSSA  %s: atteso %r, avuto %r" % (nome, atteso, avuto))


# --- la percentuale
prova("meta'", 50.0, A.percentuale(40, 80))
prova("niente fatto", 0.0, A.percentuale(0, 80))
prova("oltre il piano NON si taglia", 125.0, A.percentuale(100, 80))
prova("piano a zero: non si sa", None, A.percentuale(10, 0))
prova("piano vuoto: non si sa", None, A.percentuale(10, None))
prova("piano vuoto non e' zero", None, A.percentuale(0, None))

# --- la barra
prova("barra a meta'", 50.0, A.larghezza_barra(50.0))
prova("barra si ferma a 100", 100.0, A.larghezza_barra(125.0))
prova("barra di cio' che non si sa", 0.0, A.larghezza_barra(None))
prova("barra non va sotto zero", 0.0, A.larghezza_barra(-3.0))

# --- una voce di costo
S01 = {"codice": "S01", "descrizione": "Esperto supporto scolastico", "ruolo": "Esperto",
       "partner": "GdV", "tariffa": 20, "ore_monte": 550}
r = A.riga_spesa(S01, 207)
prova("ore fatte", 207.0, r["ore_fatte"])
prova("importo a piano", 11000.0, r["importo_piano"])
prova("importo maturato", 4140.0, r["importo_fatto"])
prova("importo residuo", 6860.0, r["importo_residuo"])
prova("percentuale della voce", 37.6, r["percentuale"])
prova("non e' oltre il piano", False, r["oltre_il_piano"])

# il caso che distingue: una voce SENZA monte ore
r2 = A.riga_spesa({"codice": "X", "descrizione": "senza piano", "tariffa": 16, "ore_monte": None}, 10)
prova("senza piano: percentuale None", None, r2["percentuale"])
prova("senza piano: si dichiara", True, r2["senza_piano"])
prova("senza piano: l'importo fatto c'e' lo stesso", 160.0, r2["importo_fatto"])
prova("senza piano: niente residuo inventato", None, r2["importo_residuo"])

# le MEZZE ore esistono (nei dati veri: 21,5 · 34,5 · 655,0): non si arrotondano
rm = A.riga_spesa({"codice": "A01", "descrizione": "Animatore", "tariffa": 20, "ore_monte": 120}, 21.5)
prova("mezze ore non arrotondate", 21.5, rm["ore_fatte"])
prova("mezze ore nell'importo", 430.0, rm["importo_fatto"])
prova("mezze ore nel residuo", 98.5, rm["ore_residue"])
tm = A.totale([rm])
prova("mezze ore nel totale", 21.5, tm["ore_fatte"])

# una voce gia' sforata
r3 = A.riga_spesa({"codice": "Y", "descrizione": "sforata", "tariffa": 10, "ore_monte": 10}, 13)
prova("sforata: percentuale vera", 130.0, r3["percentuale"])
prova("sforata: la barra resta a 100", 100.0, r3["barra"])
prova("sforata: lo dichiara", True, r3["oltre_il_piano"])
prova("sforata: residuo negativo, non zero", -30.0, r3["importo_residuo"])

# --- il totale
t = A.totale([r, r2, r3])
prova("totale ore fatte", 230.0, t["ore_fatte"])
prova("totale importo fatto", 4430.0, t["importo_fatto"])
prova("il piano NON conta la voce senza piano", 11100.0, t["importo_piano"])
prova("quante voci senza piano", 1, t["senza_piano"])
prova("percentuale del totale", 39.9, t["percentuale"])

# --- gli indicatori
i = A.riga_indicatore("minori_supportati", "Minori supportati", 212)
prova("target dal file del Ministero", 140, i["target"])
prova("oltre il target: la percentuale lo dice", 151.4, i["percentuale"])
prova("oltre il target: la barra no", 100.0, i["barra"])
prova("raggiunto", True, i["raggiunto"])
prova("non mancano piu'", 0, i["mancano"])

i2 = A.riga_indicatore("minori_supportati", "Minori supportati", 70)
prova("a meta' strada", 50.0, i2["percentuale"])
prova("quanti ne mancano", 70, i2["mancano"])
prova("non raggiunto", False, i2["raggiunto"])

i3 = A.riga_indicatore("non_esiste", "Senza target", 5)
prova("indicatore senza target: niente percentuale", None, i3["percentuale"])
prova("indicatore senza target: niente «mancano»", None, i3["mancano"])

print("\n%d prove, %d rosse" % (ok + rosse, rosse))
sys.exit(1 if rosse else 0)
