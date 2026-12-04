(function () {
  var BATCH = 12;

  function mountList() {
    var list = document.querySelector(".digest-list");
    if (!list || list.getAttribute("data-mounted")) return;
    list.setAttribute("data-mounted", "1");
    var items = Array.prototype.slice.call(list.children);
    if (items.length <= BATCH) return;
    var shown = BATCH;

    function apply() {
      items.forEach(function (item, index) {
        item.classList.toggle("is-pending", index >= shown);
      });
    }

    apply();
    var sentinel = document.createElement("div");
    sentinel.className = "digest-sentinel";
    sentinel.setAttribute("aria-hidden", "true");
    list.after(sentinel);
    if (!("IntersectionObserver" in window)) {
      shown = items.length;
      apply();
      return;
    }
    var observer = new IntersectionObserver(function (entries) {
      if (!entries.some(function (entry) { return entry.isIntersecting; })) return;
      shown = Math.min(items.length, shown + BATCH);
      apply();
      if (shown >= items.length) observer.disconnect();
    });
    observer.observe(sentinel);
  }

  function pad(value) {
    return (value < 10 ? "0" : "") + value;
  }

  function mountDeck() {
    var deck = document.querySelector(".deck");
    if (!deck) return;
    var stage = deck.querySelector(".deck-stage");
    var img = deck.querySelector("img");
    var countEl = deck.querySelector(".deck-count");
    var prev = deck.querySelector(".deck-prev");
    var next = deck.querySelector(".deck-next");
    var expand = deck.querySelector(".deck-expand");
    var total = Number(deck.getAttribute("data-count"));
    var base = deck.getAttribute("data-base");
    var title = deck.getAttribute("data-title") || "";
    var index = 1;

    function src(page) {
      return base + pad(page) + ".png";
    }

    function warm(page) {
      if (page < 1 || page > total) return;
      var preload = new Image();
      preload.src = src(page);
    }

    function show(page) {
      if (page < 1 || page > total || page === index) return;
      index = page;
      img.src = src(page);
      img.alt = "Slide " + page + " of " + total + (title ? ", " + title : "");
      countEl.textContent = page + " / " + total;
      prev.disabled = page === 1;
      next.disabled = page === total;
      warm(page + 1);
      warm(page - 1);
    }

    function fullscreenElement() {
      return document.fullscreenElement || document.webkitFullscreenElement || null;
    }

    function setExpanded(value) {
      var overlay = value && fullscreenElement() !== deck;
      deck.classList.toggle("is-expanded", overlay);
      document.documentElement.classList.toggle("deck-open", overlay);
      if (expand) expand.textContent = value ? "Close" : "Expand";
    }

    var expandTimer = 0;

    function enter() {
      clearTimeout(expandTimer);
      var request = deck.requestFullscreen || deck.webkitRequestFullscreen;
      if (request) {
        try {
          var pending = request.call(deck);
          if (pending && pending.catch) pending.catch(function () { setExpanded(true); });
        } catch (err) {
          setExpanded(true);
        }
      }
      expandTimer = setTimeout(function () {
        if (fullscreenElement() !== deck) setExpanded(true);
      }, 80);
    }

    function leave() {
      clearTimeout(expandTimer);
      var exit = document.exitFullscreen || document.webkitExitFullscreen;
      if (fullscreenElement() && exit) exit.call(document);
      setExpanded(false);
    }

    if (expand) {
      expand.addEventListener("click", function (event) {
        event.stopPropagation();
        if (expand.textContent === "Close") leave();
        else enter();
      });
    }
    function onFullscreen() {
      if (fullscreenElement() === deck) setExpanded(true);
      else if (!deck.classList.contains("is-expanded")) setExpanded(false);
    }
    document.addEventListener("fullscreenchange", onFullscreen);
    document.addEventListener("webkitfullscreenchange", onFullscreen);

    deck.addEventListener("click", function (event) {
      if (deck.getAttribute("data-swipe") === "1") {
        deck.removeAttribute("data-swipe");
        return;
      }
      if (event.target.closest(".deck-prev")) show(index - 1);
      else if (event.target.closest(".deck-next")) show(index + 1);
    });

    var startX = 0;
    var startY = 0;
    stage.addEventListener("pointerdown", function (event) {
      startX = event.clientX;
      startY = event.clientY;
    });
    stage.addEventListener("pointerup", function (event) {
      var dx = event.clientX - startX;
      var dy = event.clientY - startY;
      if (Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy)) return;
      deck.setAttribute("data-swipe", "1");
      show(dx < 0 ? index + 1 : index - 1);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && deck.classList.contains("is-expanded")) {
        event.preventDefault();
        leave();
        return;
      }
      if (event.altKey || event.metaKey || event.ctrlKey) return;
      var page = index;
      if (event.key === "ArrowRight") page += 1;
      else if (event.key === "ArrowLeft") page -= 1;
      else if (event.key === "Home") page = 1;
      else if (event.key === "End") page = total;
      else return;
      if (page === index) return;
      event.preventDefault();
      show(page);
    });

    warm(2);
  }

  mountList();
  mountDeck();
})();
