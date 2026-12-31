/* Banco della barra che scende sull'iPhone (gestione.html 3.8).
   Non ricopia la regola: ESTRAE spostaBarra() dal file vero e la esegue con finti window/screen/document.
   Si lancia con:  node apayaye/gestione/banco_barra.js   (dalla radice del deposito) */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const PAGINA = path.join(__dirname, "..", "gestione.html");
const testo = fs.readFileSync(PAGINA, "utf8");

const inizio = testo.indexOf("function spostaBarra()");
if (inizio < 0) { console.error("ROSSA: spostaBarra() non c'e' piu' in gestione.html"); process.exit(1); }
const fine = testo.indexOf("\nspostaBarra();", inizio);
if (fine < 0) { console.error("ROSSA: non trovo la chiamata di spostaBarra()"); process.exit(1); }
const sorgente = testo.slice(inizio, fine);

let rosse = 0, prove = 0;
function dice(che, atteso, avuto) {
  prove++;
  const ok = JSON.stringify(atteso) === JSON.stringify(avuto);
  if (!ok) { rosse++; console.log("ROSSA  " + che + ": atteso " + JSON.stringify(atteso) + ", avuto " + JSON.stringify(avuto)); }
}

/* un finto che si comporta come il vero: screen.width e' in PUNTI del dispositivo, innerWidth in px della pagina */
function gira(opt) {
  const scritte = [];
  const finto = {
    window: { screen: opt.screen, innerWidth: opt.innerWidth },
    document: { documentElement: { style: { setProperty: (k, v) => {
      if (opt.documentRotto) throw new Error("niente style");
      scritte.push([k, v]);
    } } } }
  };
  const ctx = vm.createContext(finto);
  vm.runInContext(sorgente + "\n__px = spostaBarra();", ctx);
  return { px: ctx.__px, scritte };
}

const IPHONE = { width: 393, height: 852 };

/* 1-2. iPhone a grandezza normale: 5 mm = 27,5 punti -> 28 px */
let r = gira({ screen: IPHONE, innerWidth: 393 });
dice("iPhone 393/393 scende di 28 px", 28, r.px);
dice("iPhone 393/393 scrive --scendi", [["--scendi", "28px"]], r.scritte);

/* 3. la pagina rimpicciolita di Gianluca (808 px CSS su 393 punti): i millimetri restano 5 */
r = gira({ screen: IPHONE, innerWidth: 808 });
dice("iPhone rimpicciolito 393/808", 57, r.px);

/* 4. rimpicciolita a meta' strada */
r = gira({ screen: IPHONE, innerWidth: 500 });
dice("iPhone 393/500", 35, r.px);

/* 5-6. fuori dal telefono non si muove niente */
dice("computer 1920", 0, gira({ screen: { width: 1920 }, innerWidth: 1920 }).px);
dice("iPad 1024", 0, gira({ screen: { width: 1024 }, innerWidth: 1024 }).px);

/* 7-8. il confine dichiarato: 820 punti */
dice("820 punti e' telefono", 28, gira({ screen: { width: 820 }, innerWidth: 820 }).px);
dice("821 punti non lo e'", 0, gira({ screen: { width: 821 }, innerWidth: 821 }).px);

/* 9-10. uno zoom che non torna vale 1, non manda la barra a fondo pagina */
dice("zoom assurdo 393/100", 28, gira({ screen: IPHONE, innerWidth: 100 }).px);
dice("zoom assurdo 393/5000", 28, gira({ screen: IPHONE, innerWidth: 5000 }).px);

/* 11-12. un browser che non dice niente non fa cadere la pagina */
dice("niente screen", 0, gira({ screen: undefined, innerWidth: 393 }).px);
dice("niente innerWidth", 28, gira({ screen: IPHONE, innerWidth: 0 }).px);

/* 13. e nemmeno uno style che si rifiuta */
let caduta = null;
try { r = gira({ screen: IPHONE, innerWidth: 393, documentRotto: true }); } catch (e) { caduta = String(e.message); }
dice("uno style che si rifiuta non ferma la pagina", null, caduta);

/* 14. fuori dal telefono la variabile si scrive lo stesso, a zero (se restasse quella di prima, ruotando non tornerebbe su) */
dice("sul computer scrive 0px", [["--scendi", "0px"]], gira({ screen: { width: 1920 }, innerWidth: 1920 }).scritte);

console.log((rosse ? "ROSSE " + rosse + " su " : "VERDE: ") + prove + " prove");
process.exit(rosse ? 1 : 0);
