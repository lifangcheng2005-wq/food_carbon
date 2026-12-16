/**
 * Google Maps 全沙鹿區惜食地圖模組
 * - 內建 46 間沙鹿真實 7-ELEVEN 與全家門市，並於背景自動向全沙鹿開放圖資補齊更多巷弄門市（自動去重）
 * - 點擊門市即以 Google Maps 精準定位地址並提供步行／路線導航
 */
window.EcoMap = (() => {
  const { escapeHtml, showToast } = window.EcoUtils;
  const SHALU_CENTER = (window.APP_CONFIG && window.APP_CONFIG.campusCenter) || {
    lat: 24.2345,
    lng: 120.5680,
  };

  let gmap = null;
  let infoWindow = null;
  let markers = [];
  let useJsApi = false;
  let currentType = "全部";
  let allSpots = [];
  let filteredSpots = [];
  let selectedSpotId = null;

  function loadGoogleMapsSdk(apiKey) {
    return new Promise((resolve, reject) => {
      if (window.google && window.google.maps) {
        resolve();
        return;
      }
      window.__onGoogleMapsReady = () => resolve();
      const script = document.createElement("script");
      script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(
        apiKey
      )}&libraries=places&language=zh-TW&callback=__onGoogleMapsReady`;
      script.async = true;
      script.defer = true;
      script.onerror = () => reject(new Error("Google Maps JS SDK 載入失敗"));
      document.head.appendChild(script);
    });
  }

  function renderEmbedMapByQuery(queryText, zoom = 16) {
    const canvas = document.getElementById("googleMapCanvas");
    if (!canvas) return;
    const iframeUrl = `https://maps.google.com/maps?q=${encodeURIComponent(
      queryText
    )}&z=${zoom}&hl=zh-TW&output=embed`;
    canvas.innerHTML = `
      <iframe
        class="google-map-iframe"
        src="${iframeUrl}"
        loading="lazy"
        referrerpolicy="no-referrer-when-downgrade"
        title="Google Maps 沙鹿區惜食地圖"
      ></iframe>
    `;
  }

  function clearMarkers() {
    markers.forEach((m) => m.setMap(null));
    markers = [];
  }

  function createSvgPinIcon(spotType) {
    const color = spotType === "i珍食" ? "#d97706" : "#1f6f3d";
    return {
      path: window.google.maps.SymbolPath.CIRCLE,
      scale: 8.5,
      fillColor: color,
      fillOpacity: 0.95,
      strokeColor: "#ffffff",
      strokeWeight: 2,
    };
  }

  function renderJsApiMarkers(spots) {
    if (!gmap || !window.google || !window.google.maps) return;
    clearMarkers();

    const bounds = new window.google.maps.LatLngBounds();
    spots.forEach((spot) => {
      const pos = { lat: Number(spot.lat), lng: Number(spot.lng) };
      const marker = new window.google.maps.Marker({
        position: pos,
        map: gmap,
        title: spot.name,
        icon: createSvgPinIcon(spot.type),
      });

      const popupHtml = `
        <div style="font-family:'Noto Sans TC',sans-serif; max-width:240px; line-height:1.5;">
          <strong style="font-size:13px; color:#18201b;">${escapeHtml(spot.name)}</strong><br/>
          <span style="font-size:12px; color:#d97706; font-weight:600;">${escapeHtml(spot.type)}（${escapeHtml(spot.discount_rate || "優惠")}）</span><br/>
          <span style="font-size:12px; color:#647269;">${escapeHtml(spot.address || "")}</span><br/>
          <span style="font-size:12px; color:#647269;">${escapeHtml(spot.discount_window)}</span><br/>
          <a href="${escapeHtml(spot.google_maps_url)}" target="_blank" rel="noopener noreferrer"
             style="display:inline-block; margin-top:6px; padding:4px 10px; background:#1f6f3d; color:#fff; border-radius:6px; text-decoration:none; font-size:12px; font-weight:600;">
            Google Maps 導航
          </a>
        </div>
      `;

      marker.addListener("click", () => {
        infoWindow.setContent(popupHtml);
        infoWindow.open(gmap, marker);
        highlightCard(spot.id);
      });

      marker.__spotId = spot.id;
      markers.push(marker);
      bounds.extend(pos);
    });

    if (spots.length > 0) {
      gmap.fitBounds(bounds);
      const listener = window.google.maps.event.addListener(gmap, "idle", () => {
        if (gmap.getZoom() > 16) gmap.setZoom(16);
        window.google.maps.event.removeListener(listener);
      });
    }
  }

  function highlightCard(spotId) {
    selectedSpotId = spotId;
    document.querySelectorAll(".spot-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.spotId === String(spotId));
    });
  }

  function focusSpot(spot) {
    highlightCard(spot.id);
    if (useJsApi && gmap) {
      gmap.panTo({ lat: Number(spot.lat), lng: Number(spot.lng) });
      gmap.setZoom(17);
      const targetMarker = markers.find((m) => m.__spotId === spot.id);
      if (targetMarker) {
        window.google.maps.event.trigger(targetMarker, "click");
      }
    } else {
      const q = `${spot.name} ${spot.address || `${spot.lat},${spot.lng}`}`.trim();
      renderEmbedMapByQuery(q, 17);
    }
  }

  function populateChatSpotSelect(spots) {
    const select = document.getElementById("chatSpotSelect");
    if (!select) return;
    const prevValue = select.value;
    select.innerHTML = "";
    spots.forEach((spot) => {
      const opt = document.createElement("option");
      opt.value = `${spot.name}|${spot.type}`;
      opt.textContent = `[${spot.area || "沙鹿"} · ${spot.type}] ${spot.name}`;
      select.appendChild(opt);
    });
    if (prevValue && Array.from(select.options).some((o) => o.value === prevValue)) {
      select.value = prevValue;
    }
  }

  function renderSpotCards(spots) {
    const listEl = document.getElementById("spotList");
    const countEl = document.getElementById("spotCountLabel");
    if (countEl) countEl.textContent = spots.length;
    if (!listEl) return;

    listEl.innerHTML = "";
    if (!spots.length) {
      listEl.innerHTML = `<p class="muted-text">目前篩選條件查無符合的沙鹿門市。</p>`;
      return;
    }

    spots.forEach((spot) => {
      const card = document.createElement("div");
      card.className = `spot-item${spot.id === selectedSpotId ? " selected" : ""}`;
      card.dataset.spotId = String(spot.id);

      const typeColor = spot.type === "i珍食" ? "#d97706" : "#1f6f3d";
      const liveClass = spot.is_active ? "spot-live-tag active-now" : "spot-live-tag";
      const cleanStatus = String(spot.status_label || "").replace(/^🔥\s*/, "");

      card.innerHTML = `
        <div class="spot-top-tags">
          <div style="display:flex; gap:5px; align-items:center; flex-wrap:wrap;">
            <span class="badge" style="background:${typeColor}16; color:${typeColor};">
              ${escapeHtml(spot.type)} · ${escapeHtml(spot.discount_rate || "")}
            </span>
            ${spot.area ? `<span class="badge">${escapeHtml(spot.area)}</span>` : ""}
          </div>
          <span class="${liveClass}">${escapeHtml(cleanStatus)}</span>
        </div>
        <div class="spot-name">${escapeHtml(spot.name)}</div>
        <div class="spot-meta">${escapeHtml(spot.address || "")}</div>
        <div class="spot-meta">${escapeHtml(spot.discount_window)}</div>
        <div class="spot-actions">
          <a class="spot-link-btn nav-primary" href="${escapeHtml(spot.google_maps_url)}" target="_blank" rel="noopener noreferrer">
            Google 導航
          </a>
          <button type="button" class="spot-link-btn btn-report-spot">回報情報</button>
        </div>
      `;

      card.addEventListener("click", (e) => {
        if (e.target.closest("a") || e.target.closest(".btn-report-spot")) return;
        focusSpot(spot);
      });

      const reportBtn = card.querySelector(".btn-report-spot");
      reportBtn.addEventListener("click", () => {
        if (window.EcoApp && typeof window.EcoApp.switchTab === "function") {
          window.EcoApp.switchTab("panel-chat");
        }
        const select = document.getElementById("chatSpotSelect");
        const input = document.getElementById("chatMessageInput");
        if (select) select.value = `${spot.name}|${spot.type}`;
        if (input) {
          input.focus();
          input.placeholder = `回報「${spot.name}」目前架上的即期鮮食...`;
        }
        showToast(`已切換至即期品回報板並帶入「${spot.name}」`);
      });

      listEl.appendChild(card);
    });
  }

  function applyLocalFilters(updateMapView = true) {
    const areaVal = document.getElementById("spotAreaFilter")?.value || "全部";
    const keyword = (document.getElementById("spotSearchInput")?.value || "").trim().toLowerCase();

    filteredSpots = allSpots.filter((spot) => {
      const matchType = currentType === "全部" || spot.type === currentType;
      const matchArea = areaVal === "全部" || spot.area === areaVal;
      const hay = `${spot.name} ${spot.address || ""} ${spot.area || ""} ${spot.note || ""}`.toLowerCase();
      const matchKeyword = !keyword || hay.includes(keyword);
      return matchType && matchArea && matchKeyword;
    });

    renderSpotCards(filteredSpots);

    if (!updateMapView) return;
    if (useJsApi && gmap) {
      renderJsApiMarkers(filteredSpots);
    } else if (filteredSpots.length > 0 && (areaVal !== "全部" || keyword)) {
      const first = filteredSpots[0];
      renderEmbedMapByQuery(`${first.name} ${first.address || "台中市沙鹿區"}`, 16);
    } else {
      const q =
        currentType === "i珍食"
          ? "台中市沙鹿區 7-ELEVEN"
          : currentType === "友善食光"
          ? "台中市沙鹿區 全家便利商店"
          : "台中市沙鹿區 便利商店";
      renderEmbedMapByQuery(q, 14);
    }
  }

  function guessShaluArea(address, lat, lng) {
    const addr = address || "";
    if (/北勢|晉文|台灣大道六段|靜宜|弘光/.test(addr)) return "靜宜・北勢";
    if (/鎮南|正英|正德/.test(addr)) return "鎮南・屏西";
    if (/向上|屏西|自強|保寧/.test(addr)) return "向上・屏西";
    if (/光華|成功東|光大/.test(addr)) return "光華・家樂福";
    if (/中山|鹿寮/.test(addr)) return "中山・鹿寮";
    if (/沙田|興安|福壽|斗抵/.test(addr)) return "沙田・車站";
    if (/中清|清泉|西勢/.test(addr) || lat > 24.248) return "清泉・中清";
    return "沙鹿其他";
  }

  function getClientActiveStatus(spotType) {
    const hour = new Date().getHours();
    if (spotType === "i珍食") {
      const active = (hour >= 10 && hour < 17) || hour >= 20 || hour < 3;
      return {
        is_active: active,
        status_label: active ? "i珍食 65折優惠中" : hour >= 3 && hour < 10 ? "下個時段 10:00 開始" : "下個時段 20:00 開始",
      };
    }
    const active = hour >= 17 && hour <= 23;
    return {
      is_active: active,
      status_label: active ? "友善食光 7折優惠中" : "每日 17:00 開始優惠",
    };
  }

  function isDuplicateSpot(existing, name, lat, lng) {
    const norm = (s) => String(s || "").replace(/\s+|7-?ELEVEN|全家便利商店|全家|門市|店|（.*?）|\(.*?\)/gi, "").toLowerCase();
    const nNew = norm(name);
    return existing.some((s) => {
      const nOld = norm(s.name);
      if (nNew && nOld && (nNew === nOld || nNew.includes(nOld) || nOld.includes(nNew))) {
        return true;
      }
      const dLat = Math.abs(Number(s.lat) - Number(lat));
      const dLng = Math.abs(Number(s.lng) - Number(lng));
      return dLat < 0.0009 && dLng < 0.0009;
    });
  }

  async function enrichWithShaluOpenMap() {
    // 靜默於背景補充沙鹿區全境其餘巷弄 7-ELEVEN 與全家門市（自動與內建 46 間去重合併）
    const query = `
      [out:json][timeout:14];
      area["name"="沙鹿區"]->.shalu;
      (
        node["shop"="convenience"](area.shalu);
        way["shop"="convenience"](area.shalu);
      );
      out center;
    `;
    try {
      const res = await fetch("https://overpass-api.de/api/interpreter", {
        method: "POST",
        body: query,
      });
      if (!res.ok) return;
      const data = await res.json();
      let added = 0;

      (data.elements || []).forEach((el, idx) => {
        const tags = el.tags || {};
        const rawName = tags.name || tags["name:zh"] || "";
        const brand = tags.brand || tags["brand:zh"] || "";
        const branch = tags.branch || "";
        const lat = el.lat || (el.center && el.center.lat);
        const lng = el.lon || (el.center && el.center.lon);
        if (!lat || !lng) return;

        const combined = `${brand} ${rawName}`;
        let spotType = null;
        let displayName = rawName;
        let discountWindow = "";
        let discountRate = "";

        if (/7-?ELEVEN|統一超商/i.test(combined)) {
          spotType = "i珍食";
          displayName = branch ? `7-ELEVEN ${branch}` : rawName || "7-ELEVEN";
          discountWindow = "10:00-17:00 / 20:00-03:00";
          discountRate = "65折";
        } else if (/FamilyMart|全家/i.test(combined)) {
          spotType = "友善食光";
          displayName = branch ? `全家 ${branch}` : rawName || "全家便利商店";
          discountWindow = "17:00-24:00";
          discountRate = "7折";
        } else {
          return;
        }

        if (isDuplicateSpot(allSpots, displayName, lat, lng)) return;

        const street = tags["addr:street"] || "";
        const house = tags["addr:housenumber"] || "";
        const address = street ? `台中市沙鹿區${street}${house}` : "台中市沙鹿區";
        const status = getClientActiveStatus(spotType);

        allSpots.push({
          id: `osm-shalu-${el.id || idx}`,
          name: displayName,
          type: spotType,
          area: guessShaluArea(address, lat, lng),
          lat,
          lng,
          address,
          discount_window: discountWindow,
          discount_rate: discountRate,
          is_active: status.is_active,
          status_label: status.status_label,
          note: "沙鹿區實景圖資補充門市",
          google_maps_url: street
            ? `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${displayName} ${address}`)}`
            : `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`,
        });
        added += 1;
      });

      if (added > 0) {
        populateChatSpotSelect(allSpots);
        applyLocalFilters(false);
        if (useJsApi && gmap) renderJsApiMarkers(filteredSpots);
      }
    } catch {
      // 若開放圖資逾時則維持內建 46 間沙鹿真實門市，不影響使用者體驗
    }
  }

  function searchNearbyViaPlaces() {
    if (!useJsApi || !gmap || !window.google?.maps?.places) return;

    const service = new window.google.maps.places.PlacesService(gmap);
    service.nearbySearch(
      { location: SHALU_CENTER, radius: 5500, type: "convenience_store" },
      (results, status) => {
        if (status !== window.google.maps.places.PlacesServiceStatus.OK || !results?.length) {
          showToast("目前維持顯示沙鹿全區精選門市");
          return;
        }
        let added = 0;
        results.forEach((place, idx) => {
          const name = place.name || "";
          const lat = place.geometry?.location?.lat();
          const lng = place.geometry?.location?.lng();
          if (!lat || !lng) return;

          let spotType = null;
          let windowText = "";
          let rate = "";
          if (/7-?ELEVEN|7-11|統一超商/i.test(name)) {
            spotType = "i珍食";
            windowText = "10:00-17:00 / 20:00-03:00";
            rate = "65折";
          } else if (/FamilyMart|全家/i.test(name)) {
            spotType = "友善食光";
            windowText = "17:00-24:00";
            rate = "7折";
          }
          if (!spotType || isDuplicateSpot(allSpots, name, lat, lng)) return;

          const addr = place.vicinity || "台中市沙鹿區";
          const st = getClientActiveStatus(spotType);
          allSpots.push({
            id: `gplace-${idx}`,
            name,
            type: spotType,
            area: guessShaluArea(addr, lat, lng),
            lat,
            lng,
            address: addr,
            discount_window: windowText,
            discount_rate: rate,
            is_active: st.is_active,
            status_label: st.status_label,
            note: addr,
            google_maps_url: `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${name} ${addr}`)}`,
          });
          added += 1;
        });

        if (added > 0) {
          populateChatSpotSelect(allSpots);
          applyLocalFilters(true);
          showToast(`已再補充 ${added} 間沙鹿超商門市`);
        }
      }
    );
  }

  async function loadAllSpots() {
    try {
      const data = await window.EcoApi.getSpots("全部");
      allSpots = data.spots || [];
      populateChatSpotSelect(allSpots);
      applyLocalFilters(true);
      // 背景自動補充沙鹿其餘巷弄超商
      enrichWithShaluOpenMap();
    } catch (err) {
      showToast(`載入據點失敗：${err.message}`, true);
    }
  }

  async function init() {
    const apiKey = window.APP_CONFIG?.googleMapsApiKey || "";
    const refreshPlacesBtn = document.getElementById("btnRefreshPlaces");

    if (apiKey) {
      try {
        await loadGoogleMapsSdk(apiKey);
        gmap = new window.google.maps.Map(document.getElementById("googleMapCanvas"), {
          center: SHALU_CENTER,
          zoom: 14,
          mapTypeControl: true,
          streetViewControl: false,
          fullscreenControl: true,
        });
        infoWindow = new window.google.maps.InfoWindow();
        useJsApi = true;
        if (refreshPlacesBtn) refreshPlacesBtn.style.display = "inline-flex";
      } catch {
        useJsApi = false;
      }
    }

    document.querySelectorAll(".btn-filter[data-type]").forEach((btn) => {
      btn.addEventListener("click", () => {
        currentType = btn.dataset.type;
        document.querySelectorAll(".btn-filter[data-type]").forEach((b) => {
          b.classList.toggle("active", b.dataset.type === currentType);
        });
        applyLocalFilters(true);
      });
    });

    document.getElementById("spotAreaFilter")?.addEventListener("change", () => applyLocalFilters(true));
    document.getElementById("spotSearchInput")?.addEventListener("input", () => applyLocalFilters(false));

    document.getElementById("btnCenterCampus")?.addEventListener("click", () => {
      const areaEl = document.getElementById("spotAreaFilter");
      const searchEl = document.getElementById("spotSearchInput");
      if (areaEl) areaEl.value = "全部";
      if (searchEl) searchEl.value = "";
      currentType = "全部";
      document.querySelectorAll(".btn-filter[data-type]").forEach((b) => {
        b.classList.toggle("active", b.dataset.type === "全部");
      });
      if (useJsApi && gmap) {
        gmap.panTo(SHALU_CENTER);
        gmap.setZoom(14);
      }
      applyLocalFilters(true);
    });

    refreshPlacesBtn?.addEventListener("click", searchNearbyViaPlaces);
    await loadAllSpots();
  }

  return {
    init,
    getSpots: () => allSpots,
  };
})();
