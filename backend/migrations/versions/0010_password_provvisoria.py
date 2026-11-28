"""password provvisoria: chi si registra la riceve per email e poi la cambia

Revision ID: 0010
Revises: 0009

deve_cambiare: vero finche' l'utente entra con una password provvisoria
(quella mandata all'iscrizione o quella data dall'amministratore). L'app gli
chiede di sceglierne una sua prima di giocare.
password_cambiata_il: quando ha scelto la sua; il backoffice lo mostra come
prova che la famiglia ha davvero cominciato.

Solo colonne nuove con un valore di partenza: chi c'e' gia' non cambia.
"""
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("alter table giochi_utenti add column if not exists deve_cambiare boolean not null default false;")
    op.execute("alter table giochi_utenti add column if not exists password_cambiata_il timestamptz;")


def downgrade():
    op.execute("alter table giochi_utenti drop column if exists password_cambiata_il;")
    op.execute("alter table giochi_utenti drop column if exists deve_cambiare;")
