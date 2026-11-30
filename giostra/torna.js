/* Il pulsante «← La Giostra»: compare solo quando l'app e' stata aperta dal portale
   «La Giostra» installato sulla schermata Home. Li' le app si aprono a schermo pieno,
   senza la barra dell'indirizzo, e senza questo pulsante non ci sarebbe modo di tornare al menu. */
(function(){
  var CHIAVE="gdv-da-giostra";
  try{ if(/[?&]da=giostra(&|$)/.test(location.search)) sessionStorage.setItem(CHIAVE,"1"); }catch(e){}
  var daGiostra=false; try{ daGiostra=sessionStorage.getItem(CHIAVE)==="1"; }catch(e){}
  if(!daGiostra) return;
  var qui=document.currentScript&&document.currentScript.src;
  var menu=qui?new URL("./",qui).href:"/diario/giostra/";
  function metti(){
    if(document.getElementById("gdvTornaGiostra")) return;
    var a=document.createElement("a"); a.id="gdvTornaGiostra"; a.href=menu; a.textContent="← La Giostra";
    a.setAttribute("aria-label","Torna al menu de La Giostra della Vita");
    a.onclick=function(){ try{ sessionStorage.removeItem(CHIAVE); }catch(e){} };
    a.style.cssText="position:fixed;left:10px;bottom:calc(10px + env(safe-area-inset-bottom,0px));z-index:2147483000;"+
      "background:#FFC83D;color:#222;font:700 14px/1 system-ui,-apple-system,sans-serif;text-decoration:none;"+
      "padding:9px 13px;border-radius:999px;box-shadow:0 4px 14px rgba(0,0,0,.25);opacity:.95";
    document.body.appendChild(a);
  }
  if(document.body) metti(); else document.addEventListener("DOMContentLoaded",metti);
})();
