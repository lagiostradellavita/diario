#!/bin/sh
set -e

echo "Applico le migrazioni al database..."
n=0
until alembic upgrade head; do
  n=$((n + 1))
  if [ "$n" -ge 30 ]; then
    echo "Database non raggiungibile. Interrompo."
    exit 1
  fi
  echo "Database non ancora pronto, riprovo tra 2s ($n/30)..."
  sleep 2
done

# APAYAYE: il suo archivio si prepara solo se e' configurato, e se non risponde
# non ferma le altre app (Leggo e Conto e il Diario Salute partono lo stesso).
if [ -n "$APAYAYE_DATABASE_URL" ] && [ -n "$APAYAYE_SECRET_KEY" ]; then
  echo "Preparo l'archivio di APAYAYE..."
  n=0
  until python -m apayaye.init_db; do
    n=$((n + 1))
    if [ "$n" -ge 15 ]; then
      echo "Archivio di APAYAYE non raggiungibile: parto senza prepararlo."
      break
    fi
    echo "Archivio di APAYAYE non ancora pronto, riprovo tra 2s ($n/15)..."
    sleep 2
  done
fi

echo "Avvio Giostra Digital Lab (Diario Salute, Leggo e Conto, APAYAYE)..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
