/* Twitter Spam Detection - JavaScript antarmuka
   Semua teks dari pengguna dimasukkan lewat textContent (bukan innerHTML) agar aman dari XSS. */
(function () {
  "use strict";

  var APP = window.APP || { icons: {}, maxLength: 1000, urls: {} };
  var COLORS = { spam: "#e5383b", non_spam: "#12a150" };
  function labelText(l) { return (APP.labels && APP.labels[l]) || l; }

  /* ---------- Helper ---------- */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function svg(name, cls) {
    var wrap = document.createElement("span");
    wrap.innerHTML = '<svg class="icon ' + (cls || "") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (APP.icons[name] || "") + "</svg>";
    return wrap.firstChild;
  }

  function el(tag, props, children) {
    var node = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      if (k === "class") node.className = props[k];
      else if (k === "text") node.textContent = props[k];
      else node.setAttribute(k, props[k]);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function formatDate(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString("id-ID", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  function formatPercent(p) {
    return (p === null || p === undefined) ? "–" : (p * 100).toFixed(1) + "%";
  }

  function api(url, options) {
    options = options || {};
    return fetch(url, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok || data.ok === false) {
          throw new Error(data.error || "Terjadi kesalahan. Silakan coba lagi.");
        }
        return data;
      });
    }, function () {
      throw new Error("Tidak dapat terhubung ke server. Periksa koneksi Anda.");
    });
  }

  /* ---------- Toast ---------- */
  function toast(message, type) {
    type = type || "info";
    var stack = $("#toasts");
    var iconName = type === "success" ? "check" : type === "error" ? "alert" : "info";
    var node = el("div", { class: "toast " + type, role: type === "error" ? "alert" : "status" }, [
      svg(iconName), el("span", { text: message })
    ]);
    stack.appendChild(node);
    setTimeout(function () {
      node.classList.add("out");
      setTimeout(function () { node.remove(); }, 260);
    }, 4200);
  }

  /* ---------- Modal konfirmasi ---------- */
  var modal = $("#confirmModal");
  var pendingResolve = null;
  function closeModal(result) {
    modal.hidden = true;
    document.body.style.overflow = "";
    if (pendingResolve) { pendingResolve(result); pendingResolve = null; }
  }
  function confirmDialog(opts) {
    $("#confirmTitle").textContent = opts.title || "Hapus data?";
    $("#confirmText").textContent = opts.text || "";
    $("#confirmOk").textContent = opts.confirmText || "Hapus";
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    $("#confirmOk").focus();
    return new Promise(function (resolve) { pendingResolve = resolve; });
  }
  modal.addEventListener("click", function (e) { if (e.target.hasAttribute("data-close")) closeModal(false); });
  $("#confirmOk").addEventListener("click", function () { closeModal(true); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !modal.hidden) closeModal(false);
    if (e.key === "Escape") document.body.classList.remove("menu-open");
  });

  /* ---------- Sidebar mobile ---------- */
  $("#menuBtn").addEventListener("click", function () { document.body.classList.toggle("menu-open"); });
  $("#scrim").addEventListener("click", function () { document.body.classList.remove("menu-open"); });

  /* ---------- Waktu lokal untuk elemen <time> dari server ---------- */
  $all("time[data-iso]").forEach(function (t) { t.textContent = formatDate(t.getAttribute("data-iso")); });

  /* ======================================================================
     Dashboard
     ====================================================================== */
  function initDashboard() {
    var donut = null, bars = null;

    function setStat(id, value) { $(id).textContent = value; }

    function renderCharts(data) {
      var donutBox = $("#donutChart").parentNode;
      var barsBox = $("#activityChart").parentNode;
      if (!window.Chart) {
        [donutBox, barsBox].forEach(function (b) {
          b.replaceChildren(el("div", { class: "chart-fallback", text: "Grafik tidak dapat dimuat (Chart.js membutuhkan koneksi internet)." }));
        });
        return;
      }
      Chart.defaults.font.family = '"Inter", system-ui, sans-serif';
      Chart.defaults.color = "#5a6a8a";

      var legend = $("#donutLegend");
      legend.replaceChildren(
        el("span", {}, [el("i", { style: "background:" + COLORS.spam }), document.createTextNode("SPAM · " + data.spam)]),
        el("span", {}, [el("i", { style: "background:" + COLORS.non_spam }), document.createTextNode("Non-Spam · " + data.non_spam)])
      );

      if (donut) donut.destroy();
      donut = new Chart($("#donutChart"), {
        type: "doughnut",
        data: {
          labels: ["Spam", "Non-Spam"],
          datasets: [{
            data: data.total ? [data.spam, data.non_spam] : [0, 1],
            backgroundColor: data.total ? [COLORS.spam, COLORS.non_spam] : ["#e3e9f6", "#e3e9f6"],
            borderWidth: 3, borderColor: "#fff", hoverOffset: 6
          }]
        },
        options: {
          maintainAspectRatio: false, cutout: "68%",
          plugins: { legend: { display: false }, tooltip: { enabled: data.total > 0 } }
        }
      });

      var labels = data.activity.map(function (d) {
        var dt = new Date(d.date + "T00:00:00");
        return dt.toLocaleDateString("id-ID", { day: "numeric", month: "short" });
      });
      if (bars) bars.destroy();
      bars = new Chart($("#activityChart"), {
        type: "bar",
        data: {
          labels: labels,
          datasets: [
            { label: "Non-Spam", data: data.activity.map(function (d) { return d.non_spam; }), backgroundColor: COLORS.non_spam, borderRadius: 4, borderSkipped: false },
            { label: "Spam", data: data.activity.map(function (d) { return d.spam; }), backgroundColor: COLORS.spam, borderRadius: 4, borderSkipped: false }
          ]
        },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          plugins: { legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } } },
          scales: {
            x: { stacked: true, grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 7 } },
            y: { stacked: true, beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#eef2fa" } }
          }
        }
      });
    }

    function renderRecent(items) {
      var list = $("#recentList");
      list.replaceChildren();
      $("#recentEmpty").hidden = items.length > 0;
      items.forEach(function (it) {
        var li = el("li", {}, [
          el("a", { href: "/history/" + it.id, class: "r-link" }, [
            badge(it.label),
            el("span", { class: "r-msg", text: it.message }),
            el("span", { class: "r-time", text: formatDate(it.created_at) })
          ])
        ]);
        list.appendChild(li);
      });
    }

    var offset = -new Date().getTimezoneOffset();
    api("/api/stats?tz_offset=" + offset).then(function (data) {
      setStat("#statTotal", data.total);
      setStat("#statSpam", data.spam);
      setStat("#statNonSpam", data.non_spam);
      setStat("#statPercent", data.spam_percent + "%");
      renderRecent(data.recent);
      renderCharts(data);
    }).catch(function (err) { toast(err.message, "error"); });
  }

  function badge(label) {
    var isSpam = label === "SPAM";
    return el("span", { class: "badge " + (isSpam ? "spam" : "ham") }, [
      svg(isSpam ? "alert" : "check"), document.createTextNode(labelText(label))
    ]);
  }

  /* ======================================================================
     Deteksi
     ====================================================================== */
  function initDetect() {
    var form = $("#detectForm"), area = $("#message"), wrap = $("#textareaWrap");
    var counter = $("#counter"), errorBox = $("#fieldError");
    var analyzeBtn = $("#analyzeBtn"), busy = false;

    function updateCounter() {
      var n = area.value.length;
      counter.textContent = n + " / " + APP.maxLength;
      counter.classList.toggle("warn", n >= APP.maxLength * 0.9 && n < APP.maxLength);
      counter.classList.toggle("max", n >= APP.maxLength);
      if (n > 0) clearError();
    }
    function showError(msg) {
      errorBox.textContent = msg; errorBox.hidden = false;
      wrap.classList.remove("invalid"); void wrap.offsetWidth; wrap.classList.add("invalid");
    }
    function clearError() { errorBox.hidden = true; wrap.classList.remove("invalid"); }

    area.addEventListener("input", updateCounter);
    area.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); form.requestSubmit(); }
    });

    $("#clearBtn").addEventListener("click", function () {
      area.value = ""; updateCounter(); clearError();
      $("#resultCard").hidden = true; $("#resultPlaceholder").hidden = false;
      area.focus();
    });

    $all("#examples .chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        area.value = chip.getAttribute("data-text");
        updateCounter(); area.focus();
      });
    });

    function setLoading(on) {
      busy = on;
      analyzeBtn.classList.toggle("loading", on);
      analyzeBtn.disabled = on;
      $(".btn-label", analyzeBtn).textContent = on ? "Menganalisis…" : "Analisis Komentar";
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (busy) return;
      var text = area.value.trim();
      if (!text) {
        showError("Komentar tidak boleh kosong.");
        toast("Silakan isi komentar Twitter terlebih dahulu.", "error");
        area.focus();
        return;
      }
      setLoading(true);
      var started = Date.now();
      api("/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text })
      }).then(function (data) {
        // jeda minimal agar indikator loading terlihat halus
        var wait = Math.max(0, 450 - (Date.now() - started));
        setTimeout(function () {
          setLoading(false);
          renderResult(data.result);
          toast("Analisis selesai: komentar terdeteksi " + labelText(data.result.label) + ".", "success");
        }, wait);
      }).catch(function (err) {
        setLoading(false);
        toast(err.message, "error");
      });
    });

    function renderResult(r) {
      var isSpam = r.label === "SPAM";
      var card = $("#resultCard");
      card.className = "card result-card " + (isSpam ? "spam" : "ham");
      $("#resultPlaceholder").hidden = true;
      card.hidden = false;

      var iconBox = $("#resultIcon");
      iconBox.className = "result-badge " + (isSpam ? "spam" : "ham");
      iconBox.replaceChildren(svg(isSpam ? "alert" : "check"));

      var label = $("#resultLabel");
      label.textContent = labelText(r.label);
      label.className = "result-label " + (isSpam ? "spam" : "ham");
      $("#resultExplain").textContent = r.explanation;

      var hasProba = r.prob_spam !== null && r.prob_spam !== undefined;
      $("#probBox").hidden = !hasProba;
      if (hasProba) {
        $("#probSpamText").textContent = formatPercent(r.prob_spam);
        $("#probNonSpamText").textContent = formatPercent(r.prob_nonspam);
        $("#probSpamBar").style.width = "0"; $("#probNonSpamBar").style.width = "0";
        requestAnimationFrame(function () { requestAnimationFrame(function () {
          $("#probSpamBar").style.width = (r.prob_spam * 100) + "%";
          $("#probNonSpamBar").style.width = (r.prob_nonspam * 100) + "%";
        }); });
      }

      var list = $("#termsList");
      list.replaceChildren();
      var terms = [];
      (r.terms.spam || []).forEach(function (t) { terms.push({ term: t.term, cls: "chip-spam" }); });
      (r.terms.non_spam || []).forEach(function (t) { terms.push({ term: t.term, cls: "chip-ham" }); });
      $("#termsBox").hidden = terms.length === 0;
      terms.forEach(function (t) { list.appendChild(el("span", { class: "chip static " + t.cls, text: t.term })); });

      var sig = $("#signalsList");
      sig.replaceChildren();
      (r.signals || []).forEach(function (s) {
        sig.appendChild(el("span", { class: "chip static" + (s.flag ? " chip-spam" : ""), text: s.label + ": " + s.value }));
      });
      $("#signalsBox").hidden = !(r.signals && r.signals.length);

      $("#resultMessage").textContent = r.message;
      $("#resultTime").textContent = formatDate(r.created_at);
      $("#resultDetail").setAttribute("href", r.detail_url);

      if (window.matchMedia("(max-width: 991px)").matches) card.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    updateCounter();
  }

  /* ======================================================================
     Riwayat
     ====================================================================== */
  function initHistory() {
    var state = { q: "", label: "", sort: "newest", page: 1 };
    var body = $("#historyBody"), pager = $("#pager"), empty = $("#historyEmpty"), tableWrap = $("#tableWrap");
    var timer = null, requestId = 0;

    function skeleton() {
      body.replaceChildren();
      for (var i = 0; i < 4; i++) {
        var tr = el("tr", { class: "skeleton" });
        for (var j = 0; j < 5; j++) tr.appendChild(el("td", {}, [el("div")]));
        body.appendChild(tr);
      }
    }

    function load() {
      var id = ++requestId;
      var qs = "q=" + encodeURIComponent(state.q) + "&label=" + state.label + "&sort=" + state.sort + "&page=" + state.page;
      if (!body.children.length) skeleton();
      api("/api/history?" + qs).then(function (data) {
        if (id !== requestId) return;
        state.page = data.page;
        render(data);
      }).catch(function (err) { toast(err.message, "error"); });
    }

    function render(data) {
      body.replaceChildren();
      var filtered = state.q || state.label;
      empty.hidden = data.total > 0;
      tableWrap.hidden = data.total === 0;
      pager.hidden = data.total === 0;
      $("#clearAllBtn").hidden = data.total === 0 && !filtered;
      if (data.total === 0) {
        $("#emptyTitle").textContent = filtered ? "Tidak ada hasil" : "Belum ada riwayat";
        $("#emptyText").textContent = filtered ? "Coba ubah kata kunci atau filter pencarian." : "Komentar yang Anda analisis akan tersimpan dan muncul di sini.";
        $("#emptyCta").hidden = !!filtered;
        return;
      }

      data.items.forEach(function (it) {
        var tr = el("tr", {}, [
          el("td", { class: "msg-cell", "data-label": "Komentar" }, [el("div", { class: "msg-clip", text: it.message })]),
          el("td", { "data-label": "Hasil" }, [badge(it.label)]),
          el("td", { "data-label": "Probabilitas", text: formatPercent(it.probability) }),
          el("td", { "data-label": "Waktu analisis", text: formatDate(it.created_at) }),
          el("td", { class: "actions-cell" }, [actions(it)])
        ]);
        body.appendChild(tr);
      });

      var from = (data.page - 1) * data.per_page + 1;
      var to = Math.min(data.total, data.page * data.per_page);
      $("#pagerInfo").textContent = "Menampilkan " + from + "–" + to + " dari " + data.total + " analisis";
      $("#pagerPage").textContent = "Halaman " + data.page + " / " + data.pages;
      $("#prevPage").disabled = data.page <= 1;
      $("#nextPage").disabled = data.page >= data.pages;
    }

    function actions(it) {
      var view = el("a", { class: "tbl-btn", href: it.detail_url, title: "Lihat detail", "aria-label": "Lihat detail analisis " + it.id }, [svg("eye")]);
      var del = el("button", { class: "tbl-btn danger", type: "button", title: "Hapus", "aria-label": "Hapus analisis " + it.id }, [svg("trash")]);
      del.addEventListener("click", function () {
        confirmDialog({ title: "Hapus riwayat ini?", text: "Data analisis ini akan dihapus secara permanen.", confirmText: "Ya, hapus" }).then(function (ok) {
          if (!ok) return;
          api("/api/history/" + it.id, { method: "DELETE" }).then(function () {
            toast("Riwayat berhasil dihapus.", "success"); load();
          }).catch(function (err) { toast(err.message, "error"); });
        });
      });
      return el("div", { class: "row-actions" }, [view, del]);
    }

    $("#searchInput").addEventListener("input", function (e) {
      clearTimeout(timer);
      timer = setTimeout(function () { state.q = e.target.value.trim(); state.page = 1; load(); }, 280);
    });
    $("#labelFilter").addEventListener("change", function (e) { state.label = e.target.value; state.page = 1; load(); });
    $("#sortSelect").addEventListener("change", function (e) { state.sort = e.target.value; state.page = 1; load(); });
    $("#prevPage").addEventListener("click", function () { if (state.page > 1) { state.page--; load(); } });
    $("#nextPage").addEventListener("click", function () { state.page++; load(); });

    $("#clearAllBtn").addEventListener("click", function () {
      confirmDialog({ title: "Hapus semua riwayat?", text: "Seluruh data analisis dan statistik dashboard akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.", confirmText: "Hapus semua" }).then(function (ok) {
        if (!ok) return;
        api("/api/history", { method: "DELETE" }).then(function (d) {
          toast(d.deleted + " riwayat dihapus.", "success"); state.page = 1; load();
        }).catch(function (err) { toast(err.message, "error"); });
      });
    });

    load();
  }

  /* ======================================================================
     Detail
     ====================================================================== */
  function initDetail() {
    var btn = $("#deleteBtn");
    if (!btn) return;
    btn.addEventListener("click", function () {
      confirmDialog({ title: "Hapus riwayat ini?", text: "Data analisis ini akan dihapus secara permanen.", confirmText: "Ya, hapus" }).then(function (ok) {
        if (!ok) return;
        api("/api/history/" + btn.getAttribute("data-id"), { method: "DELETE" }).then(function () {
          window.location.href = APP.urls.history;
        }).catch(function (err) { toast(err.message, "error"); });
      });
    });
  }

  var page = document.body.getAttribute("data-page");
  if (page === "dashboard") initDashboard();
  else if (page === "detect") initDetect();
  else if (page === "history") initHistory();
  else if (page === "detail") initDetail();
})();
