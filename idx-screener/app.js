async function loadData() {
  const res = await fetch("data/screened.json?_=" + Date.now());
  const data = await res.json();

  document.getElementById("updated").textContent =
    "Update terakhir: " + new Date(data.updated_at).toLocaleString("id-ID");

  renderRecommended(data.recommended);
  renderTable("table-kotegawa", data.kotegawa_list);
  renderTable("table-volume", data.volume_spike_list);
}

function renderRecommended(items) {
  const el = document.getElementById("recommended");
  el.innerHTML = items.map(r => `
    <div class="bg-slate-800 rounded-xl p-4 border border-slate-700">
      <div class="flex justify-between items-center mb-2">
        <span class="text-lg font-bold">${r.symbol}</span>
        <span class="text-slate-400">Rp ${r.price.toLocaleString("id-ID")}</span>
      </div>
      <div class="text-sm space-y-1">
        <div>Entry: <span class="text-slate-300">Rp ${r.entry?.toLocaleString("id-ID") ?? "-"}</span></div>
        <div>Stop Loss: <span class="text-red-400">Rp ${r.stop_loss?.toLocaleString("id-ID") ?? "-"}</span></div>
        <div>Take Profit: <span class="text-green-400">Rp ${r.take_profit?.toLocaleString("id-ID") ?? "-"}</span></div>
      </div>
    </div>
  `).join("") || "<p class='text-slate-400'>Tidak ada sinyal hari ini.</p>";
}

function renderTable(id, rows) {
  const el = document.getElementById(id);
  el.innerHTML = `
    <thead class="text-left text-slate-400 border-b border-slate-700">
      <tr><th class="py-2">Kode</th><th>Harga</th><th>Vol Ratio</th><th>ATR14</th></tr>
    </thead>
    <tbody>
      ${rows.map(r => `
        <tr class="border-b border-slate-800">
          <td class="py-2 font-medium">${r.symbol}</td>
          <td>Rp ${r.price.toLocaleString("id-ID")}</td>
          <td>${r.vol_ratio ?? "-"}x</td>
          <td>${r.atr14 ?? "-"}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

loadData();
