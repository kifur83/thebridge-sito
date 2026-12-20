/* The Bridge · script del sito
   1) fa comparire i blocchi mentre si scorre (una volta sola)
   2) lettori audio del podcast
   3) ricerca e filtro per tema nell'archivio */
(function () {
  "use strict";
  window.tbPronto = true;

  // --- 1. comparsa allo scorrimento
  var blocchi = document.querySelectorAll(".rivela");
  if ("IntersectionObserver" in window) {
    var osservatore = new IntersectionObserver(function (voci) {
      voci.forEach(function (v) {
        if (v.isIntersecting) {
          v.target.classList.add("visibile");
          osservatore.unobserve(v.target); // una volta sola
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
    blocchi.forEach(function (b) { osservatore.observe(b); });
  } else {
    blocchi.forEach(function (b) { b.classList.add("visibile"); });
  }

  // --- 2. podcast: un solo lettore alla volta; conta gli ascolti in Umami (una volta per episodio)
  var lettori = document.querySelectorAll("audio[data-episodio]");
  lettori.forEach(function (a) {
    var contato = false;
    a.addEventListener("play", function () {
      lettori.forEach(function (altro) { if (altro !== a) altro.pause(); });
      if (!contato && window.umami && typeof window.umami.track === "function") {
        window.umami.track("ascolta", { episodio: a.getAttribute("data-episodio") });
        contato = true;
      }
    });
  });

  // --- 3. archivio
  var strumenti = document.querySelector(".strumenti-archivio");
  if (!strumenti) return;
  strumenti.hidden = false; // senza JavaScript i controlli restano nascosti e l'elenco è completo

  var campo = document.getElementById("cerca");
  var filtri = strumenti.querySelectorAll(".filtro");
  var voci = document.querySelectorAll(".voce");
  var mesi = document.querySelectorAll(".mese");
  var nessuno = document.querySelector(".nessun-risultato");
  var esito = strumenti.querySelector(".risultati");
  var temaScelto = "";

  function normalizza(s) {
    return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }

  function aggiorna() {
    var parole = normalizza(campo.value.trim()).split(/\s+/).filter(Boolean);
    var visibili = 0;
    voci.forEach(function (v) {
      var testo = normalizza(v.getAttribute("data-cerca") || "");
      var okTema = !temaScelto || v.getAttribute("data-tema") === temaScelto;
      var okTesto = parole.every(function (p) { return testo.indexOf(p) !== -1; });
      v.hidden = !(okTema && okTesto);
      if (!v.hidden) visibili++;
    });
    mesi.forEach(function (m) {
      m.hidden = !m.querySelector(".voce:not([hidden])");
    });
    nessuno.hidden = visibili !== 0;
    var filtrato = parole.length || temaScelto;
    esito.textContent = filtrato ? visibili + (visibili === 1 ? " numero trovato" : " numeri trovati") : "";
  }

  campo.addEventListener("input", aggiorna);
  filtri.forEach(function (b) {
    b.addEventListener("click", function () {
      temaScelto = b.getAttribute("data-tema");
      filtri.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      aggiorna();
    });
  });
})();
