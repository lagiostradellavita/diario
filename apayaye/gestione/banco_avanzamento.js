/* Banco: disegna la schermata Avanzamento con un server finto e MISURA il risultato.
   Dati INVENTATI. Prende le funzioni dal file vero, non da una copia. */
const fs = require("fs");
const H = fs.readFileSync("C:/Users/utente/Documents/GitHub/diario/apayaye/gestione.html", "utf8")
            .replace(/\r\n/g, "\n");
const dentro = H.match(/\/\* -+ AVANZAMENTO[\s\S]*?(?=\/\* -+ CATALOGO)/);
if (!dentro) { console.log("NON TROVO il blocco della vista"); process.exit(1); }

let ok = 0, rosse = 0;
const prova = (n, atteso, avuto) => {
  if (atteso === avuto) ok++;
  else { rosse++; console.log("  ROSSA  " + n + ": atteso " + JSON.stringify(atteso) + ", avuto " + JSON.stringify(avuto)); }
};

// il poco che la vista si aspetta dalla pagina
const elementi = {};
const ctx = {
  esc: s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])),
  $: id => elementi[id],
  api: async () => RISPOSTA,
  console,
};
const RISPOSTA = {
  spese: {
    gruppi: [{
      partner: "GdV",
      righe: [
        { codice: "S01", descrizione: "Esperto supporto scolastico", tariffa: 20, ore_piano: 550,
          ore_fatte: 207, ore_residue: 343, importo_piano: 11000, importo_fatto: 4140,
          importo_residuo: 6860, percentuale: 37.6, barra: 37.6, oltre_il_piano: false, senza_piano: false },
        { codice: "Y", descrizione: "Voce sforata", tariffa: 10, ore_piano: 10, ore_fatte: 13,
          ore_residue: -3, importo_piano: 100, importo_fatto: 130, importo_residuo: -30,
          percentuale: 130, barra: 100, oltre_il_piano: true, senza_piano: false },
        { codice: "X", descrizione: "Senza piano", tariffa: 16, ore_piano: null, ore_fatte: 10,
          ore_residue: null, importo_piano: null, importo_fatto: 160, importo_residuo: null,
          percentuale: null, barra: 0, oltre_il_piano: false, senza_piano: true },
      ],
      totale: { voci: 3, ore_piano: 560, ore_fatte: 230, ore_residue: 330, importo_piano: 11100,
                importo_fatto: 4430, importo_residuo: 6670, percentuale: 39.9, barra: 39.9, senza_piano: 1 },
    }],
    totale: { voci: 3, ore_piano: 560, ore_fatte: 230, ore_residue: 330, importo_piano: 11100,
              importo_fatto: 4430, importo_residuo: 6670, percentuale: 39.9, barra: 39.9, senza_piano: 1 },
  },
  indicatori: [
    { nome: "minori_supportati", etichetta: "Minori supportati", valore: 212, target: 140,
      mancano: 0, percentuale: 151.4, barra: 100, raggiunto: true, nota: "Esclusi i rinunciatari." },
    { nome: "organizzazioni", etichetta: "Organizzazioni coinvolte", valore: 2, target: 2,
      mancano: 0, percentuale: 100, barra: 100, raggiunto: true, nota: "" },
    { nome: "senza", etichetta: "Senza target", valore: 7, target: null,
      mancano: null, percentuale: null, barra: 0, raggiunto: false, nota: "" },
  ],
  fonte_target: "file del Ministero",
};

const vm = require("vm");
vm.createContext(ctx);
vm.runInContext(dentro[0], ctx);

// una schermata finta: m.innerHTML e il div av-body
let pagina = "";
const m = { set innerHTML(v) { pagina = v; } , get innerHTML(){ return pagina; } };
elementi["av-body"] = { set innerHTML(v) { pagina += v; }, get innerHTML(){ return pagina; } };

(async () => {
  await ctx.vistaAvanzamento(m);

  // --- quello che l'utente deve VEDERE
  prova("una barra per ogni voce (3), per i due totali e per i tre indicatori",
        8, (pagina.match(/av-barra/g) || []).length);
  prova("la percentuale della voce c'e'", true, pagina.includes("37,6%"));
  prova("i valori assoluti ci sono (maturato)", true, pagina.includes("4.140,00\u00a0\u20ac"));
  prova("i valori assoluti ci sono (a piano)", true, pagina.includes("11.000,00\u00a0\u20ac"));
  prova("le ore in cifra", true, pagina.includes("207\u00a0h"));
  prova("il residuo in euro", true, pagina.includes("6.860,00\u00a0\u20ac"));

  // --- la voce oltre il piano
  prova("oltre il piano: la percentuale VERA, non tagliata", true, pagina.includes("130%"));
  prova("oltre il piano: lo dice a parole", true, pagina.includes("oltre il piano"));
  const larghezze = [...pagina.matchAll(/av-dentro[^"]*" style="width:([\d.]+)%/g)].map(x => Number(x[1]));
  prova("nessuna barra passa il 100", true, larghezze.every(x => x <= 100));
  prova("la barra della voce sforata e' piena", true, larghezze.includes(100));

  // --- la voce senza piano
  prova("senza piano: non inventa uno zero", true, pagina.includes("non a piano"));
  prova("senza piano: dice dove si rimedia", true, pagina.includes("monte ore non impostato nel Catalogo"));

  // --- gli indicatori
  prova("indicatore: valore e target", true, pagina.includes("212") && pagina.includes("su 140"));
  prova("indicatore: target raggiunto", true, pagina.includes("target raggiunto"));
  prova("indicatore senza target: niente barra inventata", true, pagina.includes("nessun target"));
  prova("indicatore senza target: nessuna percentuale in testa", false, pagina.includes("non a piano\u003c/div\u003e\u003c/div\u003e\u003cdiv class=\"av-barra"));
  // il colore: oltre il TARGET e' un bene, oltre il PIANO e' un guaio
  const indBlocco = pagina.slice(pagina.indexOf("Minori supportati"), pagina.indexOf("Organizzazioni"));
  prova("indicatore oltre il target: VERDE, non rosso", true, /av-dentro v"/.test(indBlocco));
  prova("indicatore oltre il target: non rosso", false, /av-dentro r"/.test(indBlocco));

  // --- i colori parlano
  prova("una voce in ritardo non e' verde", false, /av-dentro v" style="width:37.6/.test(pagina));
  prova("la voce sforata e' rossa", true, /av-dentro r"/.test(pagina));

  console.log("\n" + (ok + rosse) + " prove, " + rosse + " rosse");
  process.exit(rosse ? 1 : 0);
})();
