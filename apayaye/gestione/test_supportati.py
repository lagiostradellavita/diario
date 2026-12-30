# -*- coding: utf-8 -*-
"""«Minori supportati» conta chi ha fatto attivita', non chi e' iscritto.

Regola di Gianluca, 30/12/2026: «devo valutare solamente chi ha fatto attivita',
non tutti quelli iscritti». E' il numero che si dichiara al Ministero: contare
gli iscritti lo gonfia (sulla schermata diceva 212 su un target di 140).

La SQL non si ricopia qui: si ESTRAE dal file vero e si ESEGUE su un database
in memoria. Se qualcuno la cambia, questa prova lo vede. Dati INVENTATI.
"""
import io, os, re, sqlite3, sys

RADICE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(RADICE, "backend", "app", "routers", "avanzamento.py")

ok, rosse = 0, 0


def prova(nome, atteso, avuto):
    global ok, rosse
    if atteso == avuto:
        ok += 1
        print("  ok  " + nome)
    else:
        rosse += 1
        print("  NO  " + nome + "  [atteso %r, avuto %r]" % (atteso, avuto))


sorgente = io.open(FILE, encoding="utf-8").read()


def sql_di(dentro):
    """La stringa SQL dell'execute assegnato a <dentro>, presa dal file vero."""
    m = re.search(re.escape(dentro) + r"\s*=\s*db\.execute\(text\(\s*((?:\s*\"[^\"]*\"\s*)+)\)", sorgente)
    assert m, "non trovo la query di " + dentro
    return "".join(re.findall(r'"([^"]*)"', m.group(1)))


Q_SUP = sql_di("supportati")
Q_ISC = sql_di("iscritti")
print("La query dei supportati, presa dal file vero:")
print("   " + Q_SUP)

db = sqlite3.connect(":memory:")
db.executescript("""
create table minori (id integer primary key, stato text);
create table presenze (id integer primary key, sessione_id int, minore_id int, ore real);
""")
# 1 e 2 hanno fatto attivita'.  3: iscritto, mai venuto.  4: presenza di ZERO ore.
# 5: rinunciatario, ma con ore.  2 ha DUE presenze: deve contare una volta sola.
db.executemany("insert into minori (id, stato) values (?,?)", [
    (1, "Nuovo inserimento"), (2, "Concluso"), (3, "Nuovo inserimento"),
    (4, "Nuovo inserimento"), (5, "Rinunciatario"),
])
db.executemany("insert into presenze (sessione_id, minore_id, ore) values (?,?,?)", [
    (10, 1, 3), (10, 2, 2), (11, 2, 4), (10, 4, 0), (10, 5, 5),
])
db.commit()

sup = db.execute(Q_SUP).fetchone()[0]
isc = db.execute(Q_ISC).fetchone()[0]

print("\n=== il numero che si dichiara al Ministero ===")
prova("supportati = SOLO chi ha fatto attivita' (sono 1 e 2)", 2, sup)
prova("l'iscritto che non e' mai venuto NON conta", True, sup < 3)
prova("una presenza di ZERO ore non e' attivita'", True, sup < 3)
prova("chi viene due volte conta UNA volta", 2, sup)
prova("il rinunciatario non conta nemmeno con le ore", True, sup != 3)

print("\n=== e gli iscritti restano una cosa a parte ===")
prova("iscritti = tutti meno i rinunciatari", 4, isc)
prova("iscritti e supportati NON sono lo stesso numero", True, isc != sup)

print("\n=== il difetto di prima diventerebbe rosso ===")
vecchia = "select count(*) from minori where coalesce(stato,'') <> 'Rinunciatario'"
prova("la vecchia regola diceva 4 dove la nuova dice 2", 4, db.execute(vecchia).fetchone()[0])
prova("la query di adesso NON e' piu' quella", True, Q_SUP.strip() != vecchia)

print("\n=== il conto non si fa a mano da nessun'altra parte ===")
prova("una sola query conta i supportati", 1, len(re.findall(r"count\(distinct p\.minore_id\)", sorgente)))

print("\n%d prove, %d rosse" % (ok + rosse, rosse))
sys.exit(1 if rosse else 0)
