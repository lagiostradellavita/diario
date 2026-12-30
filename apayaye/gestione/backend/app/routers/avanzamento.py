"""Avanzamento del progetto: quanto si e' fatto di quello che era a piano.

Due domande in una schermata sola:
  - le SPESE, voce di costo per voce di costo (ore a piano dal catalogo degli incarichi,
    ore fatte dalle timbrature chiuse, importi = ore x tariffa);
  - gli INDICATORI del Ministero (minori supportati, organizzazioni), col loro target.

Il conto sta tutto in regole/avanzamento.py (funzioni pure, provate in
test_avanzamento.py): qui si leggono solo le righe. Sola lettura.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text

from ..deps import get_session, richiedi
from ..regole import avanzamento as AV

router = APIRouter(prefix="/avanzamento", tags=["avanzamento"])

SOLO_UFFICIO = richiedi("ufficio", "admin")

# Gli enti del partenariato: e' l'indicatore «NR. DI ORGANIZZAZIONI COINVOLTE»,
# che non si ricava dall'archivio perche' non dipende da quello che si fa.
ORGANIZZAZIONI = ("GdV", "Bocs")


@router.get("")
def avanzamento(u: dict = Depends(SOLO_UFFICIO), db=Depends(get_session)):
    inc = db.execute(text(
        "select id, codice, descrizione, ruolo, tariffa, partner, ore_monte, attivo "
        "from catalogo_incarichi where coalesce(attivo, true) order by partner, codice, id"
    )).mappings().all()

    ore = dict(db.execute(text(
        "select incarico_id, coalesce(sum(extract(epoch from (uscita - entrata))/3600.0), 0) "
        "from timbrature where uscita is not null and incarico_id is not null "
        "group by incarico_id"
    )).all())

    righe = [AV.riga_spesa(dict(i), ore.get(i["id"], 0)) for i in inc]

    gruppi = []
    for p in sorted({r["partner"] for r in righe}):
        voci = [r for r in righe if r["partner"] == p]
        gruppi.append({"partner": p, "righe": voci, "totale": AV.totale(voci)})

    # --- gli indicatori: gli stessi conteggi della schermata Indicatori
    m = db.execute(text(
        "select count(*) from minori where coalesce(stato,'') <> 'Rinunciatario'"
    )).scalar() or 0
    indicatori = [
        AV.riga_indicatore("minori_supportati", "Minori supportati", int(m),
                           nota="Minori in elenco, esclusi i rinunciatari."),
        AV.riga_indicatore("organizzazioni", "Organizzazioni coinvolte", len(ORGANIZZAZIONI),
                           nota="Enti del terzo settore del partenariato."),
    ]

    return {
        "spese": {"gruppi": gruppi, "totale": AV.totale(righe)},
        "indicatori": indicatori,
        "fonte_target": "J54C25000220004__Indicatori_Target_02122025.xlsx (cartella 10 - Regis)",
    }
