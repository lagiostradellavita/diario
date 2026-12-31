/* Banco della grandezza del testo (gestione.html 3.9).
   Non ricopia la regola: ESTRAE il blocco fra TESTO-INIZIO e TESTO-FINE dal file vero e lo esegue
   con un finto document e un finto localStorage.  node apayaye/gestione/banco_testo.js */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const testo = fs.readFileSync(path.join(__dirname, "..", "gestione.html"), "utf8").replace(/\r\n/g, "\n");
const m = testo.match(/\/\* TESTO-INIZIO[\s\S]*?\/\* TESTO-FINE \*\//);
if (!m) { console.error("ROSSA: il blocco TESTO-INIZIO/TESTO-FINE non c'e' piu'"); process.exit(1); }
const sorgente = m[0];

let rosse = 0, prove = 0;
function dice(che, atteso, avuto) {
  prove++;
  if (JSON.stringify(atteso) !== JSON.stringify(avuto)) {
    rosse++; console.log("ROSSA  " + che + ": atteso " + JSON.stringify(atteso) + ", avuto " + JSON.stringify(avuto));
  }
}

/* un finto che si comporta come il vero: due <button> e l'etichetta, e una memoria che si puo' rompere */
function pagina(memoria, memoriaRotta) {
  const elementi = {
    "testo-ora": { textContent: "" },
    "testo-giu": { disabled: false },
    "testo-su": { disabled: false },
  };
  const scritte = [];
  const ctx = {
    document: {
      documentElement: { style: { setProperty: (k, v) => scritte.push([k, v]) } },
      getElementById: (id) => elementi[id] || null,
    },
    localStorage: {
      getItem: () => { if (memoriaRotta) throw new Error("niente memoria"); return memoria === undefined ? null : memoria; },
      setItem: (k, v) => { if (memoriaRotta) throw new Error("niente memoria"); memoria = v; scritte.push(["memoria", v]); },
    },
    console,
  };
  vm.createContext(ctx);
  vm.runInContext(sorgente, ctx);
  return {
    ctx, elementi, scritte,
    scala: () => { const u = scritte.filter(x => x[0] === "--t"); return u.length ? u[u.length - 1][1] : null; },
    memoria: () => memoria,
    passo: (verso) => vm.runInContext("testoPasso(" + verso + ")", ctx),
  };
}

/* 1-3. all'apertura: si parte da 1,1 - piu' grande di com'era (1) - e l'etichetta lo dice */
let p = pagina(undefined);
dice("memoria vuota: scala 1,1", "1.1", p.scala());
dice("memoria vuota: etichetta", "110%", p.elementi["testo-ora"].textContent);
dice("memoria vuota: non scrive niente in memoria", [], p.scritte.filter(x => x[0] === "memoria"));

/* 4-6. la scelta di prima si rispetta, una scritta a caso no */
dice("memoria 1.25", "1.25", pagina("1.25").scala());
dice("memoria 7 (non e' un passo)", "1.1", pagina("7").scala());
dice("memoria senza senso", "1.1", pagina("grande").scala());

/* 7-10. A+ e A- fanno UN passo e lo ricordano */
p = pagina(undefined); dice("A+ da 1,1", "1.25", String(p.passo(1)));
dice("A+ lo ricorda", "1.25", p.memoria());
p = pagina(undefined); dice("A- da 1,1", "1", String(p.passo(-1)));
p = pagina("0.9"); p.passo(1); dice("da 0,9 due A+ arrivano a 1,1", "1.1", String(p.passo(1)));

/* 11-14. ai capi ci si ferma, e il tasto si spegne */
p = pagina("0.9");
dice("A- al minimo resta 0,9", "0.9", String(p.passo(-1)));
dice("al minimo il tasto A- e' spento", true, p.elementi["testo-giu"].disabled);
p = pagina("1.6");
dice("A+ al massimo resta 1,6", "1.6", String(p.passo(1)));
dice("al massimo il tasto A+ e' spento", true, p.elementi["testo-su"].disabled);

/* 15-17. in mezzo tutt'e due accesi, e l'etichetta segue */
p = pagina("1.25");
dice("in mezzo A- e' acceso", false, p.elementi["testo-giu"].disabled);
dice("in mezzo A+ e' acceso", false, p.elementi["testo-su"].disabled);
dice("etichetta a 1,6", "160%", pagina("1.6").elementi["testo-ora"].textContent);

/* 18. 90% si scrive 90%, non 90.00000000000001% */
dice("etichetta a 0,9", "90%", pagina("0.9").elementi["testo-ora"].textContent);

/* 19-20. in navigazione privata la memoria lancia: la pagina non deve cadere */
let caduta = null, dopo = null;
try { const q = pagina(undefined, true); dopo = String(q.passo(1)); } catch (e) { caduta = String(e.message); }
dice("una memoria che si rifiuta non ferma la pagina", null, caduta);
dice("e il testo cambia lo stesso, per questa volta", "1.25", dopo);

/* 21-23. testoLetta() da sola: senza questa prova, togliere il filtro dalla memoria non diventava rosso
   (testoApplica ha la stessa difesa, e il guasto restava invisibile dall'esterno) */
const leggi = (mem) => { const q = pagina(mem); return vm.runInContext("testoLetta()", q.ctx); };
dice("testoLetta: memoria 7 non e' un passo", 1.1, leggi("7"));
dice("testoLetta: memoria 1.4 si rispetta", 1.4, leggi("1.4"));
dice("testoLetta: memoria vuota", 1.1, leggi(undefined));

/* 24-26. il CSS: il menu a sinistra DEVE dichiarare la sua grandezza (era il difetto: un <button> senza
   font-size prende 13,3 px dal browser), e il piede della pagina deve seguire la scala */
const regolaMenu = (testo.match(/nav\.side button\{[\s\S]*?\}/) || [""])[0];
dice("il menu dichiara la grandezza", true, /font-size:\s*[\d.]+rem/.test(regolaMenu));
dice("html segue la scala", true, /html\{font-size:calc\(16px \* var\(--t/.test(testo));
dice("il corpo della pagina e' in rem, non in px", true, /body\{[^}]*font-size:\s*\.?\d*rem/.test(testo));

console.log((rosse ? "ROSSE " + rosse + " su " : "VERDE: ") + prove + " prove");
process.exit(rosse ? 1 : 0);
