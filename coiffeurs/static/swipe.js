// Swipe : à droite on valide, à gauche on ouvre les motifs de refus.
(function () {
  var carte = document.getElementById("carte");
  var refus = document.getElementById("refus");
  var formValider = document.getElementById("form-valider");
  var ouvrir = document.getElementById("ouvrir-refus");
  var fermer = document.getElementById("fermer-refus");
  function ouvrirRefus() { if (refus && refus.showModal) refus.showModal(); }
  if (ouvrir) ouvrir.addEventListener("click", ouvrirRefus);
  if (fermer) fermer.addEventListener("click", function () { refus.close(); });
  if (!carte) return;

  var x0 = null, y0 = null, dx = 0, actif = false;
  var SEUIL = 90;
  carte.addEventListener("pointerdown", function (e) {
    x0 = e.clientX; y0 = e.clientY; dx = 0; actif = false;
  });
  carte.addEventListener("pointermove", function (e) {
    if (x0 === null) return;
    dx = e.clientX - x0;
    var dy = e.clientY - y0;
    if (!actif && Math.abs(dx) > 12 && Math.abs(dx) > Math.abs(dy)) {
      actif = true;
      carte.setPointerCapture(e.pointerId);
    }
    if (!actif) return;
    carte.style.transition = "none";
    carte.style.transform = "translateX(" + dx + "px) rotate(" + dx / 28 + "deg)";
    carte.classList.toggle("vers-ok", dx > SEUIL / 2);
    carte.classList.toggle("vers-non", dx < -SEUIL / 2);
  });
  function fin() {
    if (x0 === null) return;
    var d = actif ? dx : 0;
    x0 = null;
    carte.style.transition = "";
    carte.classList.remove("vers-ok", "vers-non");
    if (d > SEUIL) {
      carte.style.transform = "translateX(120vw) rotate(18deg)";
      formValider.submit();
    } else if (d < -SEUIL && refus) {
      carte.style.transform = "";
      ouvrirRefus();
    } else {
      carte.style.transform = "";
    }
  }
  carte.addEventListener("pointerup", fin);
  carte.addEventListener("pointercancel", fin);
})();
