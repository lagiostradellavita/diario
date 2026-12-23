"""Il ponte verso l'app di contabilita', in SOLA LETTURA.

Un server che chiede a un altro server, con una chiave dedicata
(APAYAYE_PONTE_CHIAVE). Passano SOLO TOTALI: mai un nome, un codice fiscale, una
scuola o l'id di un minore o di un operatore. Senza la chiave il ponte e' chiuso."""
import hmac
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import text

from ..config import settings
from ..deps import get_session
from .indicatori import indicatori as _indicatori

router = APIRouter(prefix="/ponte", tags=["ponte"])


def solo_ponte(x_ponte_chiave: Optional[str] = Header(None)) -> None:
    attesa = (settings.ponte_chiave or "").strip()
    if len(attesa) < 24:
        raise HTTPException(status_code=503, detail="Il collegamento non e' configurato su questo server")
    if not hmac.compare_digest((x_ponte_chiave or "").strip().encode(), attesa.encode()):
        raise HTTPException(status_code=401, detail="Chiave del collegamento non valida")


@router.get("/riepilogo")
def riepilogo(_: None = Depends(solo_ponte), db=Depends(get_session)):
    ind = _indicatori(u={}, db=db)
    ore = db.execute(text(
        "select coalesce(sum(ore),0) from presenze")).scalar()
    previste = db.execute(text(
        "select coalesce(sum(ore_previste),0) from minori where stato is distinct from 'Rinunciatario'")).scalar()
    mesi = db.execute(text(
        "select to_char(t.entrata at time zone 'Europe/Rome','YYYY-MM') as mese, "
        "coalesce(i.codice,'') as codice, coalesce(i.descrizione,'Senza incarico') as incarico, "
        "round(sum(extract(epoch from (t.uscita - t.entrata))/3600.0)::numeric, 2) as ore, "
        "round(sum(extract(epoch from (t.uscita - t.entrata))/3600.0 * coalesce(i.tariffa,0))::numeric, 2) as compenso "
        "from timbrature t left join catalogo_incarichi i on i.id=t.incarico_id "
        "where t.uscita is not null group by 1,2,3 order by 1,2,3"
    )).mappings().all()
    return {
        "clp": settings.clp, "cup": settings.cup,
        "aggiornato": datetime.now(timezone.utc).isoformat(),
        "minori": ind["totale_beneficiari"], "rinunciatari": ind["rinunciatari"],
        "fuori_fascia": ind["fuori_fascia"], "senza_data": ind["senza_data"],
        "indicatori": {"C10": ind["C10"]["tot"], "C14": ind["C14"]["tot"], "T0158": ind["T0158"]},
        "ore_erogate": float(ore or 0), "ore_previste": float(previste or 0),
        "lavoro": [{"mese": r["mese"], "codice": r["codice"], "incarico": r["incarico"],
                    "ore": float(r["ore"]), "compenso": float(r["compenso"])} for r in mesi],
    }
